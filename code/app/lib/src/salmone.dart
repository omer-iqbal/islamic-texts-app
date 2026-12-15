import 'package:material_ui/material_ui.dart';
import 'package:sqflite/sqflite.dart';

import 'lane_html.dart';
import 'settings.dart';

/// One article of Salmone's dictionary, or only the passages of it that a root owns.
class SalmoneEntry {
  const SalmoneEntry(this.rootAr, this.page, this.passages, {this.sourceAr, this.partial = false});
  final String rootAr;
  final String? page; // of the 1889 edition
  final List<String> passages; // HTML, drawn by laneSpan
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
        [for (final r in shown) r['body_html'] as String],
        sourceAr: l['source_ar'] as String?,
        partial: partial,
      ),
    );
  }
  return out;
}

/// Salmone's articles for one root, a tab of the dictionary screen.
class SalmoneView extends StatelessWidget {
  const SalmoneView({super.key, required this.entries});
  final List<SalmoneEntry>? entries; // null: loading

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
                  : Padding(
                      padding: const EdgeInsets.only(bottom: 10),
                      child: Text.rich(
                        laneSpan(e.passages[i - 1], text, labelColor: pal.accent),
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
