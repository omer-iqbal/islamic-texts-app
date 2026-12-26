/// A hadith commentary read as a book, from the Library: what comes before its first book (the author's
/// introduction, and what the print puts there: a publisher's foreword, the editors' study), then the
/// books of the collection it comments on. A book lists its records in the print's order, the headings and
/// each hadith, and a record opens on the Hadith screen's commentary screen (commentary.dart).
///
/// Where a book begins is read from the data: its linked heading (hadith_commentary_chapter), or, when the copy
/// has none, the first record on one of its hadith. Nothing is stored or matched here.
library;

import 'package:material_ui/material_ui.dart';
import 'package:sqflite/sqflite.dart';

import '../app.dart';
import '../commentary.dart';
import '../content.dart';
import '../lookup.dart';
import '../settings.dart';
import '../shamela_text.dart';
import 'titles.dart';

/// One hadith commentary.
class SharhEdition {
  const SharhEdition(this.id, this.work, this.collection, this.title, this.author, this.print);
  final String id, work, collection, title, author, print;

  /// The author's death, from 'Ibn Hajar (d. 852 AH)'.
  int get diedAh => int.tryParse(RegExp(r'd\. (\d+)').firstMatch(author)?[1] ?? '') ?? 9999;
}

Future<List<SharhEdition>> sharhEditions(Database db) async => [
  for (final r in await db.rawQuery(
    'SELECT edition_id, work, collection, title, author, print FROM hadith_commentary_edition',
  ))
    SharhEdition(
      r['edition_id'] as String,
      r['work'] as String,
      r['collection'] as String,
      r['title'] as String,
      r['author'] as String,
      r['print'] as String,
    ),
];

/// Where each book begins, as (book, seq), in the collection's order: at its heading ([headings]: book to
/// seq); a book without one, at the first record on one of its hadith ([hadith]: (seq, book) in order)
/// after the book before it and before the next heading, with the headings ([isHeading]) just above that
/// record. A book the work does not comment on is left out.
List<(int book, int seq)> sharhStarts(
  List<int> books,
  Map<int, int> headings,
  List<(int seq, int book)> hadith,
  bool Function(int seq) isHeading,
) {
  final out = <(int, int)>[];
  var after = 0;
  for (final (i, b) in books.indexed) {
    var at = headings[b] ?? 0;
    if (at <= after) {
      final next = [
        for (final x in books.skip(i + 1))
          if ((headings[x] ?? 0) > after) headings[x]!,
      ].firstOrNull;
      at = 0;
      for (final (seq, book) in hadith) {
        if (book == b && seq > after && (next == null || seq < next)) {
          at = seq;
          break;
        }
      }
      if (at == 0) continue;
      while (at - 1 > after && isHeading(at - 1)) {
        at--;
      }
    }
    out.add((b, at));
    after = at;
  }
  return out;
}

/// A part of a commentary: the records from [from] to [to] (seq) on one book of the collection, or, with no
/// [book], what comes before the first.
typedef SharhPart = ({HadithBook? book, int from, int to, String? page});

/// The parts of a commentary, in reading order.
Future<List<SharhPart>> sharhParts(Content content, Database db, SharhEdition e) async {
  final books = await content.hadithBooks(e.collection);
  final h = (await content.hadith())!;
  final bookOf = {
    for (final r in await h.rawQuery('SELECT key, book_no FROM hadith WHERE collection = ?', [e.collection]))
      r['key'] as String: r['book_no'] as int?,
  };
  final records = await db.rawQuery(
    'SELECT seq, hadith_key, linked_by, first_page FROM hadith_commentary WHERE edition_id = ? ORDER BY seq',
    [e.id],
  );
  if (records.isEmpty) return const [];
  final headings = <int, int>{
    for (final r in await db.rawQuery(
      'SELECT h.book_no, min(c.seq) seq FROM hadith_commentary_chapter h '
      'JOIN hadith_commentary c ON c.edition_id = h.edition_id AND c.place = h.record '
      'WHERE h.edition_id = ? AND h.chapter_no IS NULL AND h.book_no IS NOT NULL GROUP BY h.book_no',
      [e.id],
    ))
      r['book_no'] as int: r['seq'] as int,
  };
  final isHeading = {
    for (final r in records)
      if (r['linked_by'] == 'heading') r['seq'] as int,
  };
  final hadith = [
    for (final r in records)
      if (bookOf[r['hadith_key']] case final int book) (r['seq'] as int, book),
  ];
  final starts = sharhStarts([for (final b in books) b.bookNo], headings, hadith, isHeading.contains);
  final pages = {for (final r in records) r['seq'] as int: r['first_page'] as String?};
  final first = records.first['seq'] as int, last = records.last['seq'] as int;
  final byNo = {for (final b in books) b.bookNo: b};
  return [
    if (starts.isEmpty || starts.first.$2 > first)
      (book: null, from: first, to: starts.isEmpty ? last : starts.first.$2 - 1, page: pages[first]),
    for (final (i, (b, seq)) in starts.indexed)
      (book: byNo[b], from: seq, to: i + 1 < starts.length ? starts[i + 1].$2 - 1 : last, page: pages[seq]),
  ];
}

/// 'vol. 6, p. 629'; 'vol. 6' for a page the print does not number.
String sharhPage(String? page) {
  if (page == null) return '';
  final (v, p) = volPage(page);
  return int.tryParse(p) == null ? 'vol. $v' : 'vol. $v, p. $p';
}

const frontMatter = 'Introduction and front matter';

/// A commentary's contents: its front matter and its books.
class SharhBookScreen extends StatefulWidget {
  const SharhBookScreen({super.key, required this.content, required this.db, required this.edition});
  final Content content;
  final Database db;
  final SharhEdition edition;

  @override
  State<SharhBookScreen> createState() => _SharhBookScreenState();
}

class _SharhBookScreenState extends State<SharhBookScreen> {
  // The first time, this copies the hadith database out of the APK (a few seconds).
  late final Future<List<SharhPart>> _parts = sharhParts(widget.content, widget.db, widget.edition);

  Future<void> _open(SharhPart p) => Navigator.of(context).push(
    SlideFromRight((_) => SharhPartScreen(content: widget.content, db: widget.db, edition: widget.edition, part: p)),
  );

  @override
  Widget build(BuildContext context) {
    final e = widget.edition;
    return Scaffold(
      appBar: AppBar(
        automaticallyImplyLeading: false,
        title: Text(e.author.split(' (').first, textDirection: TextDirection.ltr),
        actions: closeAction(context),
      ),
      body: FutureBuilder<List<SharhPart>>(
        future: _parts,
        builder: (context, snap) {
          if (snap.hasError) {
            return Center(child: Text('Could not open the book:\n${snap.error}', textDirection: TextDirection.ltr));
          }
          final parts = snap.data;
          if (parts == null) return const Center(child: CircularProgressIndicator());
          return ListView.builder(
            key: const ValueKey('sharh_book'),
            itemCount: parts.length + 1,
            itemBuilder: (context, i) => i == 0 ? _header(context) : _part(context, parts[i - 1]),
          );
        },
      ),
    );
  }

  Widget _header(BuildContext context) {
    final theme = Theme.of(context).textTheme;
    final e = widget.edition;
    final ar = bookTitlesAr[e.work] ?? '';
    return Padding(
      padding: const EdgeInsets.fromLTRB(16, 8, 16, 8),
      child: Column(
        crossAxisAlignment: CrossAxisAlignment.stretch,
        children: [
          if (ar.isNotEmpty)
            Text.rich(
              libraryArabic(
                ar,
                TextStyle(
                  fontSize: 26 * Settings.of(context).arabicScale,
                  height: 1.6,
                  color: Palette.of(context).accent,
                ),
              ),
              textDirection: TextDirection.rtl,
            ),
          Text(e.title, textDirection: TextDirection.ltr, textAlign: TextAlign.left, style: theme.bodyMedium),
          Text(
            '${e.author} \u00B7 ${e.print}',
            textDirection: TextDirection.ltr,
            textAlign: TextAlign.left,
            style: theme.bodySmall,
          ),
        ],
      ),
    );
  }

  Widget _part(BuildContext context, SharhPart p) {
    final pal = Palette.of(context);
    final b = p.book;
    final under = Text(
      [?b?.titleEn, sharhPage(p.page)].join(' \u00B7 '),
      textDirection: TextDirection.ltr,
      textAlign: TextAlign.left,
      style: Theme.of(context).textTheme.bodySmall,
    );
    if (b == null) {
      return ListTile(
        key: const ValueKey('sharh_front'),
        leading: Icon(Icons.menu_book_outlined, color: pal.accent),
        title: const Text(frontMatter, textDirection: TextDirection.ltr, textAlign: TextAlign.left),
        subtitle: under,
        onTap: () => _open(p),
      );
    }
    return ListTile(
      key: ValueKey('sharh_book_${b.bookNo}'),
      title: Text.rich(
        libraryArabic(
          b.titleAr,
          TextStyle(fontSize: 22 * Settings.of(context).arabicScale, height: 1.6, color: pal.ink),
        ),
        textDirection: TextDirection.rtl,
      ),
      subtitle: under,
      onTap: () => _open(p),
    );
  }
}

/// The records of one part, in the print's order: a heading in the accent colour, a hadith by its number and
/// its first words.
class SharhPartScreen extends StatefulWidget {
  const SharhPartScreen({
    super.key,
    required this.content,
    required this.db,
    required this.edition,
    required this.part,
  });
  final Content content;
  final Database db;
  final SharhEdition edition;
  final SharhPart part;

  @override
  State<SharhPartScreen> createState() => _SharhPartScreenState();
}

class _SharhPartScreenState extends State<SharhPartScreen> {
  List<Map<String, Object?>>? _rows;

  @override
  void initState() {
    super.initState();
    widget.db
        .rawQuery(
          'SELECT c.seq, c.place, c.hadith_key, c.number, c.linked_by, c.first_page, '
          'substr(coalesce(m.text, c.text), 1, 500) head FROM hadith_commentary c '
          // A hadith's text that stands apart from the commentary is shown with it (commentary.dart).
          'LEFT JOIN hadith_commentary m ON m.hadith_key = c.hadith_key AND m.edition_id = c.edition_id '
          "AND m.linked_by = 'matn' "
          "WHERE c.edition_id = ? AND c.seq BETWEEN ? AND ? AND c.linked_by <> 'matn' ORDER BY c.seq",
          [widget.edition.id, widget.part.from, widget.part.to],
        )
        .then((r) => mounted ? setState(() => _rows = r) : null);
  }

  Future<void> _open(int seq) async {
    final r = await commentaryAt(widget.db, widget.edition.id, seq);
    if (r == null || !mounted) return;
    await Navigator.of(context)
        .push(SlideFromRight((_) => CommentaryScreen(db: widget.db, record: r, onWord: lookupIn(widget.content))));
  }

  @override
  Widget build(BuildContext context) {
    final rows = _rows;
    final b = widget.part.book;
    return Scaffold(
      appBar: AppBar(
        automaticallyImplyLeading: false,
        title: b == null
            ? const Text(frontMatter, textDirection: TextDirection.ltr)
            : b.titleEn != null
            ? Text(b.titleEn!, textDirection: TextDirection.ltr)
            : Text.rich(libraryArabic(b.titleAr, const TextStyle(fontSize: 22))), // the text's own heading
        actions: closeAction(context),
      ),
      body: rows == null
          ? const Center(child: CircularProgressIndicator())
          : ListView.builder(
              key: const ValueKey('sharh_part'),
              itemCount: rows.length,
              itemBuilder: (context, i) => _record(context, rows[i]),
            ),
    );
  }

  Widget _record(BuildContext context, Map<String, Object?> r) {
    final pal = Palette.of(context);
    final size = Settings.of(context).arabicSize;
    final head = r['head'] as String, title = shamelaHeading(head);
    final heading = r['linked_by'] == 'heading' && title.isNotEmpty;
    final number = r['number'] as String?, key = r['hadith_key'] as String?;
    return ListTile(
      key: ValueKey('sharh_${r['place']}'),
      title: Text.rich(
        libraryArabic(
          heading ? title : shamelaOpening(head),
          TextStyle(
            fontSize: size * (heading ? 0.7 : 0.6),
            height: 1.7,
            color: heading ? pal.accent : pal.ink,
            fontWeight: heading ? FontWeight.w600 : null,
          ),
        ),
        textDirection: TextDirection.rtl,
        maxLines: 2,
        overflow: TextOverflow.ellipsis,
      ),
      subtitle: Text(
        [
          if (number != null)
            'No. ${westernDigits(number)}'
          else if (key != null)
            'Hadith ${key.substring(key.indexOf(':') + 1)}',
          sharhPage(r['first_page'] as String?),
        ].join(' \u00B7 '),
        textDirection: TextDirection.ltr,
        textAlign: TextAlign.left,
        style: Theme.of(context).textTheme.bodySmall,
      ),
      onTap: () => _open(r['seq'] as int),
    );
  }
}
