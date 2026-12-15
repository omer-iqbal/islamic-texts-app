import 'package:material_ui/material_ui.dart';
import 'package:sqflite/sqflite.dart';

import 'content.dart' show Segment;
import 'lane_html.dart';
import 'settings.dart';

/// One article of Salmone's dictionary, or only the passages of it that a root owns.
class SalmoneEntry {
  const SalmoneEntry(this.rootAr, this.page, this.passages, {this.sourceAr, this.partial = false});
  final String rootAr;
  final String? page; // of the 1889 edition
  final List<(int id, String html)> passages; // drawn by laneSpan
  final String? sourceAr; // the root as the digital text misprints it, when script 06 corrected it
  final bool partial; // the root is a word inside another root's article
}

/// Salmone's articles for a root key (QAC's spelling), through salmone_root_link
/// (script 06). The link is by root alone, so it serves the Quran, hadith and any
/// other text. [db] is the dictionary file (lane.sqlite); null: not in this build.
Future<List<SalmoneEntry>> salmoneEntries(Database? db, String rootBw) async {
  if (db == null) return const [];
  final links = await db.rawQuery(
    'SELECT e.id, e.root_ar, e.source_ar, e.page, l.segment_id FROM salmone_root_link l '
    'JOIN salmone_entry e ON e.id = l.entry_id WHERE l.root_bw = ? ORDER BY l.segment_id IS NOT NULL, e.id, l.segment_id',
    [rootBw],
  );
  final out = <SalmoneEntry>[];
  final done = <Object?>{};
  for (final l in links) {
    if (!done.add(l['id'])) continue; // a further passage of the same article
    final only = {
      for (final x in links)
        if (x['id'] == l['id'] && x['segment_id'] != null) x['segment_id'],
    };
    final partial = l['segment_id'] != null;
    final rows = await db.rawQuery('SELECT id, page, body_html FROM salmone_segment WHERE entry_id = ? ORDER BY seq', [
      l['id'],
    ]);
    final shown = [
      for (final r in rows)
        if (!partial || only.contains(r['id'])) r,
    ];
    if (shown.isEmpty) continue;
    out.add(
      SalmoneEntry(
        l['root_ar'] as String,
        (partial ? shown.first['page'] : l['page']) as String?,
        [for (final r in shown) (r['id'] as int, r['body_html'] as String)],
        sourceAr: l['source_ar'] as String?,
        partial: partial,
      ),
    );
  }
  return out;
}

/// One of Salmone's entries for a word, with the rule that found it (script 09).
class SalmonePassage {
  const SalmonePassage(this.id, this.page, this.html, this.rule);
  final int id;
  final String? page;
  final String html, rule;
  bool get isPhrase => rule == 'phrase';
}

/// The class of a word that script 09 links by (its word_kind): a verb with its form
/// (V4), an active or passive participle (A1, P2), a verbal noun (N8), a name (M), or W. It keeps
/// a verb from finding the noun that is written like it.
String salmoneKind(String pos, String codes) {
  final all = codes.split('|');
  var form = '1';
  for (final c in all) {
    final n = RegExp(r'^\(([IVX]+)\)$').firstMatch(c)?[1];
    if (n == null) continue;
    final i = _romans.indexOf(n);
    if (i >= 0) {
      form = '${i + 1}';
      break;
    }
  }
  if (pos == 'V') return 'V$form';
  if (all.contains('PCPL')) return '${all.contains('PASS') ? 'P' : 'A'}$form';
  if (all.contains('VN')) return 'N$form';
  return pos == 'PN' ? 'M' : 'W';
}

const _romans = ['I', 'II', 'III', 'IV', 'V', 'VI', 'VII', 'VIII', 'IX', 'X', 'XI', 'XII', 'XIII', 'XIV', 'XV'];

/// Salmone's entries for a word itself and the phrases that he lists with it
/// (salmone_word_link, script 09). They depend on the word alone, never on the verse
/// or hadith it was opened from.
Future<List<SalmonePassage>> salmonePassages(Database? db, List<Segment> segments) async {
  if (db == null) return const [];
  final out = <int, SalmonePassage>{};
  for (final s in segments) {
    if (s.type != 'STEM' || s.rootBw == null) continue;
    final rows = await db.rawQuery(
      'SELECT s.id, s.page, s.body_html, l.rule FROM salmone_word_link l JOIN salmone_segment s ON s.id = l.segment_id '
      'WHERE l.root_bw = ? AND l.lemma_ar = ? AND l.kind = ? ORDER BY l.rank',
      [s.rootBw, s.lemmaAr ?? '', salmoneKind(s.pos, s.codes)],
    );
    for (final r in rows) {
      final id = r['id'] as int;
      out[id] ??= SalmonePassage(id, r['page'] as String?, r['body_html'] as String, r['rule'] as String);
    }
  }
  return [...out.values.where((p) => !p.isPhrase), ...out.values.where((p) => p.isPhrase)];
}

/// Salmone's part of the Word page: the word's own entry, the phrases with it, and
/// under them the link to the root's whole article.
class SalmoneWordSection extends StatelessWidget {
  const SalmoneWordSection({super.key, required this.passages, required this.roots, required this.onFullEntry});
  final List<SalmonePassage>? passages; // null: loading
  final List<(String bw, String ar)> roots;
  final void Function(String rootBw, String rootAr) onFullEntry;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context).textTheme;
    final pal = Palette.of(context);
    final size = Settings.of(context);
    final text = TextStyle(fontSize: 15 * size.englishScale, height: 1.45, color: pal.ink);
    final own = passages?.where((p) => !p.isPhrase).toList();
    final phrases = passages?.where((p) => p.isPhrase).toList() ?? const [];
    Widget line(String s, {TextStyle? style}) =>
        Text(s, textDirection: TextDirection.ltr, style: style ?? theme.bodySmall);
    Widget entry(SalmonePassage p) => Text.rich(
      laneSpan(p.html, text, labelColor: pal.accent),
      key: ValueKey('salmone_passage_${p.id}'),
      textDirection: TextDirection.ltr,
    );
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        line('Salmone', style: theme.titleMedium),
        const SizedBox(height: 4),
        if (own == null)
          line('Loading...')
        else if (roots.isEmpty)
          line('This word has no root.')
        else if (own.isEmpty)
          line(
            phrases.isEmpty
                ? 'No entry for this exact word; see the full entry.'
                : 'No entry for this word alone; Salmone gives it in the phrases below.',
          ),
        for (final p in own ?? const <SalmonePassage>[]) ...[
          Padding(
            padding: const EdgeInsets.only(top: 8, bottom: 2),
            child: line(
              'Salmone ${p.page ?? ''}${_note(p.rule)}',
              style: theme.labelMedium?.copyWith(color: pal.accent),
            ),
          ),
          entry(p),
        ],
        if (phrases.isNotEmpty) ...[
          Padding(
            padding: const EdgeInsets.only(top: 12, bottom: 2),
            child: line('Phrases', style: theme.labelMedium?.copyWith(color: pal.accent)),
          ),
          for (final p in phrases) Padding(padding: const EdgeInsets.only(bottom: 4), child: entry(p)),
        ],
        if (own != null)
          for (final (bw, ar) in roots)
            Align(
              alignment: AlignmentDirectional.centerEnd,
              child: FullEntryButton(key: ValueKey('salmone_$bw'), rootAr: ar, onPressed: () => onFullEntry(bw, ar)),
            ),
      ],
    );
  }

  /// How the entry was found, when it is not simply the word's own.
  static String _note(String rule) => switch (rule) {
    'verb_form' => '  \u00B7  found by its verb form; the spelling differs',
    'participle' => '  \u00B7  Salmone heads this entry with the verb',
    'plural' => '  \u00B7  Salmone gives this plural here, with its singular',
    'verbal_noun' => '  \u00B7  Salmone gives this verbal noun here, with its verb',
    'of_verb' => "  \u00B7  no entry of its own; this is its verb's entry",
    'letters' => '  \u00B7  matched by its letters only; the vowels differ',
    'override' => '  \u00B7  matched by hand; the headword differs',
    'see' => '  \u00B7  the entry that the one above refers to',
    _ => '',
  };
}

/// A passage of a whole entry, tinted when it explains the word the entry was opened from.
class MarkedPassage extends StatelessWidget {
  const MarkedPassage({super.key, required this.marked, required this.child});
  final bool marked;
  final Widget child;

  @override
  Widget build(BuildContext context) => Container(
    margin: const EdgeInsets.only(bottom: 10),
    padding: marked ? const EdgeInsets.all(8) : EdgeInsets.zero,
    decoration: marked
        ? BoxDecoration(
            color: Palette.of(context).accent.withValues(alpha: 0.08),
            borderRadius: BorderRadius.circular(6),
          )
        : null,
    child: child,
  );
}

/// "Full entry wHy", read left to right also in the page's right-to-left direction.
class FullEntryButton extends StatelessWidget {
  const FullEntryButton({super.key, required this.rootAr, required this.onPressed});
  final String rootAr;
  final VoidCallback onPressed;

  @override
  Widget build(BuildContext context) => TextButton(
    onPressed: onPressed,
    child: Row(
      mainAxisSize: MainAxisSize.min,
      textDirection: TextDirection.ltr,
      children: [
        const Text('Full entry', textDirection: TextDirection.ltr),
        const SizedBox(width: 10),
        Text(
          rootAr,
          style: TextStyle(fontFamily: 'Hafs', fontSize: 20 * Settings.of(context).arabicScale),
        ),
      ],
    ),
  );
}

/// Salmone's articles for one root, a tab of the dictionary screen, with the entries
/// of the word it was opened from marked.
class SalmoneView extends StatelessWidget {
  const SalmoneView({super.key, required this.entries, this.marked = const {}});
  final List<SalmoneEntry>? entries; // null: loading
  final Set<int> marked; // salmone_segment ids

  @override
  Widget build(BuildContext context) {
    final entries = this.entries;
    if (entries == null) return const SizedBox.expand();
    if (entries.isEmpty) {
      return const Center(child: Text('Salmone has no entry for this root.', textDirection: TextDirection.ltr));
    }
    final pal = Palette.of(context);
    final text = TextStyle(fontSize: 15 * Settings.of(context).englishScale, height: 1.45, color: pal.ink);
    final small = Theme.of(context).textTheme.bodySmall;
    return CustomScrollView(
      key: const ValueKey('salmone'),
      slivers: [
        for (final e in entries)
          SliverPadding(
            padding: const EdgeInsets.symmetric(horizontal: 16),
            sliver: SliverList.builder(
              itemCount: e.passages.length + 1,
              itemBuilder: (context, i) => i == 0
                  ? _heading(e, pal, small)
                  : MarkedPassage(
                      marked: marked.contains(e.passages[i - 1].$1),
                      child: Text.rich(
                        laneSpan(e.passages[i - 1].$2, text, labelColor: pal.accent),
                        textDirection: TextDirection.ltr,
                      ),
                    ),
            ),
          ),
        SliverToBoxAdapter(
          child: Padding(
            padding: const EdgeInsets.fromLTRB(16, 12, 16, 32),
            child: Text(
              "H. Anthony Salmone, An Advanced Learner's Arabic-English Dictionary, 1889. "
              'Digital text: Perseus Digital Library.',
              textDirection: TextDirection.ltr,
              style: small,
            ),
          ),
        ),
      ],
    );
  }

  Widget _heading(SalmoneEntry e, Palette pal, TextStyle? small) {
    final source = e.sourceAr;
    final notes = [
      if (e.partial) const TextSpan(text: "This word is inside another root's article; only its part is shown."),
      if (source != null && !RegExp('[\u0621-\u064A]').hasMatch(source))
        const TextSpan(text: "The digital text could not read this article's Arabic; the gaps are its own."),
      if (source != null && RegExp('[\u0621-\u064A]').hasMatch(source))
        TextSpan(
          children: [
            const TextSpan(text: 'The digital text misprints this root as '),
            TextSpan(
              text: source,
              style: const TextStyle(fontFamily: 'Hafs', fontSize: 16),
            ),
            const TextSpan(text: '; its Arabic words may have the same misprint.'),
          ],
        ),
    ];
    return Padding(
      padding: const EdgeInsets.only(top: 12, bottom: 4),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          Text(
            '${e.rootAr}   (Salmone ${e.page ?? ''})',
            style: TextStyle(fontSize: 20, fontWeight: FontWeight.w600, color: pal.accent),
          ),
          for (final n in notes) Text.rich(n, textDirection: TextDirection.ltr, style: small),
        ],
      ),
    );
  }
}
