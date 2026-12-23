import 'package:material_ui/material_ui.dart';
import 'package:sqflite/sqflite.dart';

import 'lisan.dart';
import 'salmone.dart' show FullEntryButton;

/// al-Mufradat (al-Raghib) and al-Nihaya (Ibn al-Athir), from Shamela 4 (scripts d11-d13): their entries
/// are shown as Lisan's are (LisanView), the text as stored, markup hidden. Each opens at the place where
/// its author explains the word in this very verse or hadith, when he quotes it there (d12, d22).
class ShamelaBook {
  const ShamelaBook({
    required this.id,
    required this.title,
    required this.tab,
    required this.author,
    required this.citation,
    required this.quotes,
    required this.quotesWhat,
  });
  final String id; // the book column: mufradat, nihaya
  final String title, tab, author, citation;
  final String quotes; // the pattern of what the author explains, as d12 / d22 count it
  final String quotesWhat; // 'this verse', 'this hadith'

  RegExp get pattern => RegExp(quotes);
  String get explainsHere => '$author explains the word here';
}

const _digit = '0-9\u0660-\u0669\u06F0-\u06F9';

const mufradat = ShamelaBook(
  id: 'mufradat',
  title: 'al-Mufrad\u0101t',
  tab: 'Mufrad\u0101t',
  author: 'al-R\u0101ghib',
  citation:
      'al-R\u0101ghib al-I\u1E63fah\u0101n\u012B, al-Mufrad\u0101t f\u012B Ghar\u012Bb al-Qur\u02BE\u0101n, '
      'ed. \u1E62afw\u0101n \u02BFAdn\u0101n D\u0101w\u016Bd\u012B (Damascus: D\u0101r al-Qalam, 1412 AH). '
      'Digital text: al-Maktaba al-Sh\u0101mila 4, book 6119.',
  quotes: '\\[([^\\[\\]/$_digit]{2,40})/\\s*([$_digit]+)(?:\\s*-\\s*([$_digit]+))?[^\\[\\]]{0,20}\\]',
  quotesWhat: 'this verse',
);

const nihaya = ShamelaBook(
  id: 'nihaya',
  title: 'al-Nih\u0101ya',
  tab: 'Nih\u0101ya',
  author: 'Ibn al-Ath\u012Br',
  citation:
      'Ibn al-Ath\u012Br, al-Nih\u0101ya f\u012B Ghar\u012Bb al-\u1E24ad\u012Bth wa-l-Athar, ed. al-Z\u0101w\u012B '
      'and al-\u1E6Can\u0101\u1E25\u012B (Beirut: al-Maktaba al-\u02BFIlmiyya, 1399 AH / 1979). '
      'Digital text: al-Maktaba al-Sh\u0101mila 4, book 6151.',
  quotes: '\u00AB([^\u00AB\u00BB]{1,600})\u00BB',
  quotesWhat: 'this hadith',
);

/// The book's entries for a root key (QAC's spelling), in the book's order (shamela_dict_root_link). An
/// entry the copy titles just before another (text_in) is shown as the record its text is in, once.
Future<List<LisanEntry>> shamelaEntries(Database? db, ShamelaBook book, String rootBw) async {
  if (db == null) return const [];
  final rows = await db.rawQuery(
    'SELECT r.place, r.vol, r.page, r.last_vol, r.last_page, r.text FROM shamela_dict_root_link l '
    'JOIN shamela_dict_record e ON e.book = l.book AND e.place = l.place '
    'JOIN shamela_dict_record r ON r.book = l.book AND r.place = coalesce(e.text_in, e.place) '
    'WHERE l.book = ? AND l.root_bw = ? ORDER BY l.rank',
    [book.id, rootBw],
  );
  final out = <LisanEntry>[];
  final seen = <String>{};
  for (final r in rows) {
    if (!seen.add(r['place'] as String)) continue;
    final vol = r['vol'] as int, page = r['page'] as int?, text = r['text'] as String;
    final notes = <(String, String)>[];
    for (final MapEntry(key: p, value: nums) in lisanNoteMarks(text, page == null ? null : '$vol:$page').entries) {
      final n = await db.rawQuery('SELECT text FROM shamela_dict_note WHERE book = ? AND place = ?', [
        book.id,
        'editor:$p',
      ]);
      if (n.isEmpty) continue;
      for (final (number, note) in lisanNotes(n.first['text'] as String)) {
        if (nums.contains(number)) notes.add((p, note));
      }
    }
    out.add(
      LisanEntry(r['place'] as String, vol, page, r['last_vol'] as int?, r['last_page'] as int?, '', text, notes),
    );
  }
  return out;
}

/// For the Word screen: each root's entries in the book (the place of the record shown, and its pages),
/// without their text.
Future<Map<String, List<(String, String)>>> shamelaHeads(Database? db, ShamelaBook book, List<String> roots) async {
  final out = <String, List<(String, String)>>{};
  if (db == null) return out;
  for (final root in roots) {
    final rows = await db.rawQuery(
      'SELECT r.place, r.vol, r.page, r.last_vol, r.last_page FROM shamela_dict_root_link l '
      'JOIN shamela_dict_record e ON e.book = l.book AND e.place = l.place '
      'JOIN shamela_dict_record r ON r.book = l.book AND r.place = coalesce(e.text_in, e.place) '
      'WHERE l.book = ? AND l.root_bw = ? ORDER BY l.rank',
      [book.id, root],
    );
    final seen = <String>{};
    out[root] = [
      for (final r in rows)
        if (seen.add(r['place'] as String))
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

/// Where the book quotes the word's own verse or hadith: (record place, n-th match), in the book's order.
/// [wordKey] is the app's key: 'surah:ayah:word' (al-Mufradat) or 'hadith#position' (al-Nihaya).
Future<List<(String, int)>> shamelaQuotes(Database? db, ShamelaBook book, String wordKey) async {
  if (db == null) return const [];
  final i = wordKey.lastIndexOf('#');
  final rows = i < 0
      ? await db.rawQuery(
          'SELECT place, ref AS n FROM shamela_dict_quran_word WHERE book = ? AND word_key = ? ORDER BY place, ref',
          [book.id, wordKey],
        )
      : await db.rawQuery(
          'SELECT place, quote AS n FROM shamela_dict_hadith_word WHERE book = ? AND hadith_key = ? AND position = ? '
          'ORDER BY place, quote',
          [book.id, wordKey.substring(0, i), int.tryParse(wordKey.substring(i + 1)) ?? -1],
        );
  return [for (final r in rows) (r['place'] as String, r['n'] as int)];
}

/// The quotation of the word in a root's entries, if the book has one.
LisanQuote? quoteFor(ShamelaBook book, List<(String, String)> entries, List<(String, int)> quotes) {
  final places = {for (final e in entries) e.$1};
  for (final (place, n) in quotes) {
    if (places.contains(place)) return LisanQuote(place, book.pattern, n);
  }
  return null;
}

/// The Word screen's line for al-Mufradat or al-Nihaya: the entries of the word's roots, whether the author
/// quotes this verse or hadith there, and a button to each root's entries in the dictionary screen.
class ShamelaWordSection extends StatelessWidget {
  const ShamelaWordSection({
    super.key,
    required this.book,
    required this.entries,
    required this.roots,
    required this.onFullEntry,
    this.quotes = const [],
  });
  final ShamelaBook book;
  final Map<String, List<(String place, String pages)>>? entries; // by root key; null: loading
  final List<(String, int)> quotes;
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
        line(book.title, style: theme.titleMedium),
        const SizedBox(height: 4),
        if (entries == null)
          line('Loading...')
        else if (roots.isEmpty)
          line('This word has no root.')
        else
          for (final (bw, ar) in roots)
            if ((entries[bw] ?? const []).isEmpty)
              line('No entry is linked to this root.', key: ValueKey('${book.id}_none_$bw'))
            else
              Row(
                textDirection: TextDirection.ltr,
                children: [
                  Expanded(child: line(_text(entries[bw]!), key: ValueKey('${book.id}_line_$bw'))),
                  FullEntryButton(key: ValueKey('${book.id}_$bw'), rootAr: ar, onPressed: () => onFullEntry(bw, ar)),
                ],
              ),
      ],
    );
  }

  String _text(List<(String, String)> es) {
    final q = quoteFor(book, es, quotes);
    if (q != null) {
      final pages = es.firstWhere((e) => e.$1 == q.place).$2;
      return '${book.author} quotes ${book.quotesWhat} in the entry on $pages; the entry opens there.';
    }
    return '${book.author}, ${es.length == 1 ? 'entry' : 'entries'} on ${es.map((e) => e.$2).join(', ')}; '
        'the word is marked where it occurs.';
  }
}
