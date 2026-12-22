import 'package:material_ui/material_ui.dart';
import 'package:sqflite/sqflite.dart';

import 'hadith.dart' show hafsSpan;
import 'lookup.dart';
import 'salmone.dart' show FullEntryButton;
import 'settings.dart';

/// Ibn Manzur, Lisan al-'Arab, in the Dar Sadir print (Beirut, 3rd printing, 1414 AH): the edition
/// of scripts d01-d04. The text is stored as the copies have it; this file hides what is not to be
/// read (the print's page markers become page labels, the markup of the copy that fills Shamela's
/// gaps is taken out) and changes nothing else.
const lisanTitle = 'Lis\u0101n al-\u02BFArab';
const lisanCitation =
    'Ibn Man\u1E93\u016Br, Lis\u0101n al-\u02BFArab, 3rd printing (Beirut: D\u0101r \u1E62\u0101dir, 1414 AH). '
    'Digital text: al-Maktaba al-Sh\u0101mila 4, book 1462.';

/// One entry of Lisan al-'Arab linked to a root, with the editors' notes its note marks refer to.
class LisanEntry {
  const LisanEntry(this.place, this.vol, this.page, this.lastVol, this.lastPage, this.copies, this.text, this.notes);
  final String place; // the root as printed, in Buckwalter
  final int vol;
  final int? page, lastVol, lastPage;
  final String copies; // the copies its text comes from: shamela4, jk
  final String text;
  final List<(String page, String note)> notes;

  /// '4:697', '4:697-702' or '4:697-5:3'.
  String get pages {
    final first = '$vol:${page ?? ''}';
    if (lastPage == null || ((lastVol ?? vol) == vol && lastPage == page)) return first;
    return (lastVol ?? vol) == vol ? '$first-$lastPage' : '$first-$lastVol:$lastPage';
  }

  /// Part of the text is from another typing of the print: no vowel marks there.
  bool get fromOtherCopy => copies.split(';').contains('jk');
}

/// Lisan's entries for a root key (QAC's spelling), in the book's order, through lisan_root_link
/// (d03, roots.csv). [db] is the dictionary file (lane.sqlite); null: not in this build.
Future<List<LisanEntry>> lisanEntries(Database? db, String rootBw) async {
  if (db == null) return const [];
  final rows = await db.rawQuery(
    'SELECT r.place, r.vol, r.page, r.last_vol, r.last_page, r.copies, r.text FROM lisan_root_link l '
    'JOIN lisan_record r ON r.place = l.place WHERE l.root_bw = ? ORDER BY l.rank',
    [rootBw],
  );
  final out = <LisanEntry>[];
  for (final r in rows) {
    final vol = r['vol'] as int, page = r['page'] as int?, text = r['text'] as String;
    final marks = lisanNoteMarks(text, page == null ? null : '$vol:$page');
    final notes = <(String, String)>[];
    for (final MapEntry(key: p, value: nums) in marks.entries) {
      final n = await db.rawQuery('SELECT text FROM lisan_note WHERE place = ?', ['editor:$p']);
      if (n.isEmpty) continue;
      for (final (number, note) in lisanNotes(n.first['text'] as String)) {
        if (nums.contains(number)) notes.add((p, note));
      }
    }
    out.add(
      LisanEntry(
        r['place'] as String,
        vol,
        page,
        r['last_vol'] as int?,
        r['last_page'] as int?,
        r['copies'] as String,
        text,
        notes,
      ),
    );
  }
  return out;
}

final _pageMark = RegExp(r'<page n="([^"<>]*)"/>');
final _noteMark = RegExp('\u00AB([0-9\u0660-\u0669\u06F0-\u06F9]+)\u00BB');

/// The number of a note mark, whatever its digits.
int digits(String s) {
  var n = 0;
  for (final c in s.runes) {
    final d = c >= 0x06F0 ? c - 0x06F0 : (c >= 0x0660 ? c - 0x0660 : c - 0x30);
    n = n * 10 + d;
  }
  return n;
}

/// The note marks of [text], by the page ('V:P') they are on: the notes are numbered page by page.
/// [page] is the page the text starts on, when it does not open with a page marker.
Map<String, Set<int>> lisanNoteMarks(String text, String? page) {
  final out = <String, Set<int>>{};
  var at = 0;
  var current = page;
  for (final m in _pageMark.allMatches(text)) {
    _marksIn(text.substring(at, m.start), current, out);
    current = m[1];
    at = m.end;
  }
  _marksIn(text.substring(at), current, out);
  return out;
}

void _marksIn(String s, String? page, Map<String, Set<int>> out) {
  if (page == null) return;
  for (final m in _noteMark.allMatches(s)) {
    (out[page] ??= {}).add(digits(m[1]!));
  }
}

/// The notes of a page's editor record, each with its number: a note starts with "(N)" at the start
/// of a line; a line without one continues the note before it.
List<(int, String)> lisanNotes(String record) {
  final out = <(int, String)>[];
  final start = RegExp(r'^\s*\(([0-9\u0660-\u0669\u06F0-\u06F9]+)\)');
  for (final line in record.split('\n')) {
    if (line.trim().isEmpty) continue;
    final m = start.firstMatch(line);
    if (m != null) {
      out.add((digits(m[1]!), line.trim()));
    } else if (out.isNotEmpty) {
      final (n, t) = out.removeLast();
      out.add((n, '$t ${line.trim()}'));
    }
  }
  return out;
}

/// The paragraphs of a record as the reader sees them. Only markup goes: a line OpenITI wraps ("~~")
/// joins the line before; its paragraph signs ("# ") and milestones ("ms12") are taken out.
List<String> lisanParagraphs(String text) {
  final t = text
      .replaceAll(RegExp(r'\n~~'), ' ')
      .replaceAll(RegExp(r' ?\bms\d+\b'), '')
      .replaceAll(RegExp(r'^# ', multiLine: true), '');
  return [
    for (final p in t.split('\n'))
      if (p.trim().isNotEmpty) p.trim(),
  ];
}

/// [s] as the Hafs font can draw it: Hafs has no glyph for alif madda (U+0622), so it is drawn as
/// alif and the madda mark (U+0627 U+0653), Unicode's decomposition of the same letter. Only the drawing
/// changes; the stored text keeps U+0622.
String forHafs(String s) => s.replaceAll(String.fromCharCode(0x0622), String.fromCharCodes(const [0x0627, 0x0653]));

/// A paragraph for the screen: page markers as small page labels, note marks small in the accent
/// colour, other tags left out; the heading ("root:") of the entry's first paragraph in the accent.
TextSpan lisanSpan(String paragraph, TextStyle style, Color accent, {bool first = false}) {
  final small = TextStyle(fontSize: (style.fontSize ?? 20) * 0.55, color: accent);
  final spans = <InlineSpan>[];
  var rest = paragraph;
  if (first) {
    final h = RegExp('^([\u0621-\u064A\u0640\u064B-\u0652\u0670]+)\\s*:').firstMatch(rest);
    if (h != null) {
      spans.add(hafsSpan(forHafs(h[0]!), style.copyWith(color: accent, fontWeight: FontWeight.w600)));
      rest = rest.substring(h.end);
    }
  }
  final token = RegExp('<page n="([^"<>]*)"/>|\u00AB([0-9\u0660-\u0669\u06F0-\u06F9]+)\u00BB|<[^<>]*>');
  var at = 0;
  for (final m in token.allMatches(rest)) {
    if (m.start > at) spans.add(hafsSpan(forHafs(rest.substring(at, m.start)), style));
    if (m[1] != null) {
      spans.add(TextSpan(text: ' \u2039${m[1]}\u203A ', style: small));
    } else if (m[2] != null) {
      spans.add(TextSpan(text: '(${m[2]})', style: small));
    }
    at = m.end;
  }
  if (at < rest.length) spans.add(hafsSpan(forHafs(rest.substring(at)), style));
  return TextSpan(style: style, children: spans);
}

/// Lisan's entries for one root, a tab of the dictionary screen: each entry's text, right to left,
/// then the editors' notes it refers to. A word tapped or selected goes to [onWord].
class LisanView extends StatelessWidget {
  const LisanView({super.key, required this.entries, this.onWord});
  final List<LisanEntry>? entries; // null: loading
  final WordLookup? onWord;

  @override
  Widget build(BuildContext context) {
    final entries = this.entries;
    if (entries == null) return const SizedBox.expand();
    if (entries.isEmpty) {
      return const Center(child: Text('No Lis\u0101n entry is linked to this root.', textDirection: TextDirection.ltr));
    }
    final pal = Palette.of(context);
    final size = Settings.of(context);
    final small = Theme.of(context).textTheme.bodySmall;
    final text = TextStyle(fontSize: size.arabicSize * 0.7, height: 1.9, color: pal.ink);
    final note = text.copyWith(fontSize: size.arabicSize * 0.55);
    return LookupArea(
      onWord: onWord,
      child: CustomScrollView(
        key: const ValueKey('lisan'),
        slivers: [
          for (final e in entries) ...[
            SliverToBoxAdapter(
              child: Padding(
                padding: const EdgeInsets.fromLTRB(16, 12, 16, 4),
                child: Directionality(
                  textDirection: TextDirection.ltr,
                  child: Column(
                    crossAxisAlignment: CrossAxisAlignment.start,
                    children: [
                      Text(
                        '$lisanTitle  ${e.pages}',
                        key: ValueKey('lisan_entry_${e.place}'),
                        style: TextStyle(fontSize: 17, fontWeight: FontWeight.w600, color: pal.accent),
                      ),
                      if (e.fromOtherCopy)
                        Text(
                          'Part of this entry is missing from Sh\u0101mila\u2019s copy and comes from another typing '
                          'of the same print (al-J\u0101mi\u02BF al-Kab\u012Br), which has no vowel marks.',
                          style: small,
                        ),
                    ],
                  ),
                ),
              ),
            ),
            _paragraphs(e, text, pal.accent),
            if (e.notes.isNotEmpty)
              SliverPadding(
                padding: const EdgeInsets.fromLTRB(16, 4, 16, 8),
                sliver: SliverList.list(
                  children: [
                    Text("Editors' notes", textDirection: TextDirection.ltr, style: small),
                    for (final (p, n) in e.notes)
                      Padding(
                        padding: const EdgeInsets.only(top: 4),
                        child: Text.rich(
                          TextSpan(
                            children: [
                              TextSpan(
                                text: '\u2039$p\u203A ',
                                style: TextStyle(fontSize: note.fontSize! * 0.6, color: pal.accent),
                              ),
                              hafsSpan(forHafs(n), note),
                            ],
                          ),
                          textDirection: TextDirection.rtl,
                        ),
                      ),
                  ],
                ),
              ),
          ],
          SliverToBoxAdapter(
            child: Padding(
              padding: const EdgeInsets.fromLTRB(16, 12, 16, 32),
              child: Text(
                '$lisanCitation Page numbers in \u2039 \u203A are the print\u2019s.',
                textDirection: TextDirection.ltr,
                style: small,
              ),
            ),
          ),
        ],
      ),
    );
  }

  Widget _paragraphs(LisanEntry e, TextStyle text, Color accent) {
    final paragraphs = lisanParagraphs(e.text);
    return SliverPadding(
      padding: const EdgeInsets.symmetric(horizontal: 16),
      sliver: SliverList.builder(
        itemCount: paragraphs.length,
        itemBuilder: (context, i) => Padding(
          padding: const EdgeInsets.only(bottom: 6),
          child: LookupText(
            lisanSpan(paragraphs[i], text, accent, first: i == 0),
            onWord: onWord,
            textAlign: TextAlign.justify,
          ),
        ),
      ),
    );
  }
}

/// The Word screen's line for Lisan: which entries the word's roots have, and a button to each
/// root's entries in the dictionary screen. No passage for the word itself yet.
class LisanWordSection extends StatelessWidget {
  const LisanWordSection({super.key, required this.entries, required this.roots, required this.onFullEntry});
  final Map<String, List<(String place, String pages)>>? entries; // by root key; null: loading
  final List<(String bw, String ar)> roots;
  final void Function(String rootBw, String rootAr) onFullEntry;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context).textTheme;
    Widget line(String s, {TextStyle? style, Key? key}) =>
        Text(s, key: key, textDirection: TextDirection.ltr, style: style ?? theme.bodySmall);
    final entries = this.entries;
    return Column(
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        line(lisanTitle, style: theme.titleMedium),
        const SizedBox(height: 4),
        if (entries == null)
          line('Loading...')
        else if (roots.isEmpty)
          line('This word has no root.')
        else
          for (final (bw, ar) in roots)
            if ((entries[bw] ?? const []).isEmpty)
              line('No entry is linked to this root.', key: ValueKey('lisan_none_$bw'))
            else
              Row(
                textDirection: TextDirection.ltr,
                children: [
                  Expanded(
                    child: line(
                      'Ibn Man\u1E93\u016Br, ${entries[bw]!.length == 1 ? 'entry' : 'entries'} on '
                      '${entries[bw]!.map((e) => e.$2).join(', ')}',
                    ),
                  ),
                  FullEntryButton(key: ValueKey('lisan_$bw'), rootAr: ar, onPressed: () => onFullEntry(bw, ar)),
                ],
              ),
      ],
    );
  }
}

/// For the Word screen: each root's Lisan entries (place, pages), without their text.
Future<Map<String, List<(String, String)>>> lisanHeads(Database? db, List<String> roots) async {
  final out = <String, List<(String, String)>>{};
  if (db == null) return out;
  for (final root in roots) {
    final rows = await db.rawQuery(
      'SELECT r.place, r.vol, r.page, r.last_vol, r.last_page FROM lisan_root_link l '
      'JOIN lisan_record r ON r.place = l.place WHERE l.root_bw = ? ORDER BY l.rank',
      [root],
    );
    out[root] = [
      for (final r in rows)
        (
          r['place'] as String,
          LisanEntry(
            r['place'] as String,
            r['vol'] as int,
            r['page'] as int?,
            r['last_vol'] as int?,
            r['last_page'] as int?,
            '',
            '',
            const [],
          ).pages,
        ),
    ];
  }
  return out;
}
