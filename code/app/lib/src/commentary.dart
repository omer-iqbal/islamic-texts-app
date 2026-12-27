/// The hadith commentaries on the Hadith screen (code/docs/hadith-commentary-import-log.md, "For the
/// app"): the records linked to a hadith, each labelled with how it was linked, opening the record in
/// the print's text as stored in data/text; a footnote marker opens the modern editor's note of its
/// page. Where the book gives a chapter's hadith first and then the commentary on each (Ibn Raslan), the
/// record is the commentary and the hadith's text is a record of its own ('matn', hc_setout.py): the app shows
/// the hadith as the book has it, then the commentary (the user, 2026-12-24).
/// A chapter's commentary is shown above the chapter's first hadith. "Open the print" opens the
/// scan of the hadith's page, and of each record's first page, on archive.org (print_scan.dart).
library;

import 'package:material_ui/material_ui.dart';
import 'package:sqflite/sqflite.dart';

import 'lookup.dart';
import 'page_bar.dart';
import 'pinch.dart';
import 'print_scan.dart';
import 'settings.dart';
import 'shamela_text.dart';

/// One record of a commentary, as linked to the hadith asked for.
class CommentaryRecord {
  const CommentaryRecord({
    required this.editionId,
    required this.place,
    required this.seq,
    required this.title,
    required this.author,
    required this.print,
    required this.text,
    this.hadithKey,
    this.lastHadithKey,
    this.otherHadithKey,
    this.number,
    this.linkedBy = '',
    this.how = 'record',
    this.firstPage,
    this.lastPage,
    this.chapter = '',
    this.matn,
    this.matnPage,
  });
  final String editionId, place, title, author, print, text, linkedBy, how;
  final int seq;
  final String? hadithKey, lastHadithKey, otherHadithKey, number, firstPage, lastPage;

  /// The hadith's text as the book gives it, when it stands apart from the commentary, and the page it starts on.
  final String? matn, matnPage;

  /// Set for a chapter's commentary: how the chapter was linked ('agree', 'differ', 'none').
  final String chapter;

  /// The print's number in Western digits: '1541, 1542'.
  String? get printNumber => number == null ? null : westernDigits(number!);

  /// How the record was linked, in the words of the import log.
  String get label {
    final no = printNumber;
    final range = lastHadithKey == null ? '' : ' (it covers ${_num(hadithKey)}\u2013${_num(lastHadithKey)})';
    return switch (linkedBy) {
      'number_text' => 'No. $no in the print: number and text agree$range',
      'number_neighbours' => 'No. $no in the print: the records before and after agree$range',
      'number' => 'No. $no in the print: number only$range',
      'text' => 'Found by its text: the print gives no number of ours$range',
      'weak' => 'Found by its text, but the record holds little of it: check$range',
      'conflict' => "Conflict: numbered $no; its text is ${_num(otherHadithKey)}'s",
      _ => '',
    };
  }

  /// 'vol. 6, pp. 629-631'.
  String get pages {
    final a = firstPage, b = lastPage;
    if (a == null) return '';
    if (b == null || b == a) return _at(a);
    final (va, pa) = volPage(a);
    final (vb, pb) = volPage(b);
    final numbered = int.tryParse(pa) != null && int.tryParse(pb) != null;
    return va == vb && numbered ? 'vol. $va, pp. $pa\u2013$pb' : '${_at(a)} \u2013 ${_at(b)}';
  }

  /// 'vol. 6, p. 629'; 'vol. 6' for a page the print does not number ('6:None': its title pages).
  static String _at(String page) {
    final (v, p) = volPage(page);
    return int.tryParse(p) == null ? 'vol. $v' : 'vol. $v, p. $p';
  }

  /// How a scholar cites the record.
  String get citation => '$author, $title ($print), $pages.';
}

String _num(String? hadithKey) => hadithKey == null ? '?' : hadithKey.substring(hadithKey.indexOf(':') + 1);

(String, String) volPage(String page) {
  final i = page.indexOf(':');
  return i < 0 ? ('', page) : (page.substring(0, i), page.substring(i + 1));
}

/// Arabic-Indic digits as Western ones.
String westernDigits(String s) =>
    String.fromCharCodes(s.codeUnits.map((c) => c >= 0x0660 && c <= 0x0669 ? c - 0x0660 + 0x30 : c));

const _columns =
    'c.edition_id, c.place, c.seq, c.hadith_key, c.last_hadith_key, c.other_hadith_key, c.number, c.linked_by, '
    'c.first_page, c.last_page, c.text, e.title, e.author, e.print, m.text matn, m.first_page matn_page';

/// The records and their editions, each with the hadith's text that stands apart from it, if any.
const _records =
    'hadith_commentary c JOIN hadith_commentary_edition e ON e.edition_id = c.edition_id '
    "LEFT JOIN hadith_commentary m ON m.hadith_key = c.hadith_key AND m.edition_id = c.edition_id AND m.linked_by = 'matn'";

CommentaryRecord _record(Map<String, Object?> r, {String how = 'record', String chapter = ''}) => CommentaryRecord(
  editionId: r['edition_id'] as String,
  place: r['place'] as String,
  seq: r['seq'] as int,
  title: r['title'] as String,
  author: r['author'] as String,
  print: r['print'] as String,
  text: r['text'] as String,
  hadithKey: r['hadith_key'] as String?,
  lastHadithKey: r['last_hadith_key'] as String?,
  otherHadithKey: r['other_hadith_key'] as String?,
  number: r['number'] as String?,
  linkedBy: r['linked_by'] as String,
  how: how,
  firstPage: r['first_page'] as String?,
  lastPage: r['last_page'] as String?,
  chapter: chapter,
  matn: r['matn'] as String?,
  matnPage: r['matn_page'] as String?,
);

/// The records linked to one hadith, by work and the print's order.
Future<List<CommentaryRecord>> commentaryFor(Database db, String hadithKey) async => [
  for (final r in await db.rawQuery(
    'SELECT $_columns, l.how FROM $_records '
    'JOIN hadith_commentary_link l ON l.edition_id = c.edition_id AND l.place = c.place '
    "WHERE l.hadith_key = ? AND l.how <> 'matn' ORDER BY e.edition_id, c.seq",
    [hadithKey],
  ))
    _record(r, how: r['how'] as String),
];

/// The commentary on a chapter's title (Ibn Hajar on Bukhari's chapter headings), each work's record; none for a
/// record that is the title alone.
Future<List<(CommentaryRecord, double)>> chapterCommentary(Database db, String collection, int chapterNo) async => [
  for (final r in await db.rawQuery(
    'SELECT $_columns, h.hadith chapter, h.title_dice FROM $_records '
    'JOIN hadith_commentary_chapter h ON h.edition_id = c.edition_id AND h.record = c.place '
    'WHERE h.collection = ? AND h.chapter_no = ? ORDER BY e.edition_id',
    [collection, chapterNo],
  ))
    if (!titleOnly(r['text'] as String))
      (_record(r, chapter: r['chapter'] as String), (r['title_dice'] as num).toDouble()),
];

/// Whether a heading's record holds nothing but the heading: its title, tags and "* * *" set aside.
bool titleOnly(String text) => text
    .replaceAll(RegExp('<span data-type=["\']title["\'][^<>]*>.*?</span>', dotAll: true), '')
    .replaceAll(RegExp('<[^<>]*>'), '')
    .replaceAll(RegExp(r'[*\s]'), '')
    .isEmpty;

/// The chapter link's weaker kinds, in the words of the import log; '' for a plain one.
String chapterLabel(String how, double dice) => switch (how) {
  'agree' when dice < 0.5 => 'Found by its hadith; the title differs from ours',
  'differ' => 'The title agrees; the hadith after it are in another chapter',
  _ => '',
};

/// The record before or after [r] in its work ([step] -1 or 1), or null at either end. A hadith's text that
/// stands apart is no step of its own: it is shown with its commentary.
Future<CommentaryRecord?> commentaryStep(Database db, CommentaryRecord r, int step) async {
  final rows = await db.rawQuery(
    'SELECT $_columns FROM $_records WHERE c.edition_id = ? AND c.seq ${step < 0 ? '<' : '>'} ? '
    "AND c.linked_by <> 'matn' ORDER BY c.seq ${step < 0 ? 'DESC' : 'ASC'} LIMIT 1",
    [r.editionId, r.seq],
  );
  return rows.isEmpty ? null : _record(rows.first, how: 'step');
}

/// The record at [seq], its place in the work's order, or null when there is none.
Future<CommentaryRecord?> commentaryAt(Database db, String editionId, int seq) async {
  final rows = await db.rawQuery('SELECT $_columns FROM $_records WHERE c.edition_id = ? AND c.seq = ?', [
    editionId,
    seq,
  ]);
  return rows.isEmpty ? null : _record(rows.first, how: 'step');
}

/// The modern editor's notes printed on one page ('V:P'), or null.
Future<String?> editorNotes(Database db, String editionId, String page) async {
  final r = await db.rawQuery('SELECT text FROM hadith_commentary_editor WHERE key = ?', ['$editionId:editor:$page']);
  return r.isEmpty ? null : r.first['text'] as String;
}

/// The Commentary section of the Hadith screen.
class CommentarySection extends StatefulWidget {
  const CommentarySection({
    super.key,
    required this.db,
    required this.hadithKey,
    required this.hadith,
    this.firstInChapter = false,
    this.onWord,
  });
  final Future<Database?> db;
  final String hadithKey;
  final WordLookup? onWord; // a word tapped or selected in a record

  /// The hadith database, for the hadith's chapter.
  final Future<Database?> hadith;
  final bool firstInChapter;

  @override
  State<CommentarySection> createState() => _CommentarySectionState();
}

class _CommentarySectionState extends State<CommentarySection> {
  Database? _db;
  Future<PrintScan?>? _hadithScan;
  List<CommentaryRecord> _records = const [];
  List<(CommentaryRecord, double)> _chapter = const [];

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    final db = await widget.db;
    if (db == null) return;
    final h = await widget.hadith;
    if (h != null) _hadithScan = hadithScan(h, widget.hadithKey);
    final records = await commentaryFor(db, widget.hadithKey);
    var chapter = const <(CommentaryRecord, double)>[];
    if (widget.firstInChapter) {
      final r = await h?.rawQuery('SELECT collection, chapter_no FROM hadith WHERE key = ?', [widget.hadithKey]);
      if (r != null && r.isNotEmpty && r.first['chapter_no'] != null) {
        chapter = [
          for (final c in await chapterCommentary(db, r.first['collection'] as String, r.first['chapter_no'] as int))
            if (!records.any((x) => x.editionId == c.$1.editionId && x.place == c.$1.place)) c,
        ];
      }
    }
    if (!mounted) return;
    setState(() {
      _db = db;
      _records = records;
      _chapter = chapter;
    });
  }

  @override
  Widget build(BuildContext context) {
    final db = _db;
    if (db == null) return const SizedBox.shrink();
    final pal = Palette.of(context);
    final theme = Theme.of(context).textTheme;
    Widget row(CommentaryRecord r, String key, String what, String label) => ListTile(
      key: ValueKey(key),
      contentPadding: EdgeInsets.zero,
      dense: true,
      title: Text('$what \u00B7 ${r.title}', textDirection: TextDirection.ltr),
      subtitle: Text(
        [label, r.pages].where((s) => s.isNotEmpty).join(' \u00B7 '),
        textDirection: TextDirection.ltr,
        style: theme.bodySmall?.copyWith(color: r.linkedBy == 'conflict' || r.linkedBy == 'weak' ? pal.accent : null),
      ),
      trailing: const Icon(Icons.chevron_right),
      onTap: () => Navigator.of(context).push(
        MaterialPageRoute<void>(
          builder: (_) => CommentaryScreen(db: db, record: r, onWord: widget.onWord),
        ),
      ),
    );

    return Column(
      key: const ValueKey('commentary'),
      crossAxisAlignment: CrossAxisAlignment.stretch,
      children: [
        // The hadith's own page in the scan of its print (print_scan.dart).
        if (_hadithScan != null)
          PrintScanLink(key: ValueKey('hadith_scan_${widget.hadithKey}'), scan: _hadithScan!, what: 'Open the print'),
        Text(
          'Commentary',
          textDirection: TextDirection.ltr,
          style: theme.labelMedium?.copyWith(color: pal.accent),
        ),
        for (final (c, dice) in _chapter)
          row(c, 'commentary_chapter_${c.place}', 'On the chapter', chapterLabel(c.chapter, dice)),
        for (final r in _records) row(r, 'commentary_${r.place}', r.author.split(' (').first, r.label),
        if (_records.isEmpty)
          Text(
            'No record of the commentary is linked to this hadith.',
            key: const ValueKey('commentary_none'),
            textDirection: TextDirection.ltr,
            style: theme.bodySmall,
          ),
        const SizedBox(height: 18),
      ],
    );
  }
}

/// One record of a commentary, with the record before and after a tap away.
class CommentaryScreen extends StatefulWidget {
  const CommentaryScreen({super.key, required this.db, required this.record, this.onWord});
  final Database db;
  final CommentaryRecord record;
  final WordLookup? onWord; // a word tapped or selected in the text

  @override
  State<CommentaryScreen> createState() => _CommentaryScreenState();
}

class _CommentaryScreenState extends State<CommentaryScreen> {
  late CommentaryRecord _r = widget.record;
  CommentaryRecord? _before, _after;

  /// The whole print's scans, for the page marks in the text.
  PrintScans? _scans;

  @override
  void initState() {
    super.initState();
    _around();
    PrintScans.of(widget.db, _r.editionId).then((s) {
      if (mounted) setState(() => _scans = s);
    });
  }

  VoidCallback? _pageTap(String page) {
    final s = _scans?.at(page);
    return s == null ? null : () => openScan(context, s);
  }

  Future<void> _around() async {
    final r = _r;
    final before = await commentaryStep(widget.db, r, -1);
    final after = await commentaryStep(widget.db, r, 1);
    if (!mounted || r != _r) return;
    setState(() {
      _before = before;
      _after = after;
    });
  }

  void _go(CommentaryRecord r) {
    setState(() {
      _r = r;
      _before = _after = null;
    });
    _around();
  }

  Future<void> _note(String page, String number) async {
    final text = await editorNotes(widget.db, _r.editionId, page);
    if (!mounted) return;
    final pal = Palette.of(context);
    final size = Settings.of(context);
    final small = Theme.of(context).textTheme.bodySmall;
    final (v, p) = volPage(page);
    await showModalBottomSheet<void>(
      context: context,
      isScrollControlled: true,
      builder: (context) => DraggableScrollableSheet(
        expand: false,
        initialChildSize: 0.5,
        builder: (context, scroll) => ListView(
          key: const ValueKey('editor_note'),
          controller: scroll,
          padding: const EdgeInsets.all(16),
          children: [
            Text(
              "The modern editor's notes, vol. $v, p. $p (note ${westernDigits(number)}); not ${_r.author.split(' (').first}'s",
              textDirection: TextDirection.ltr,
              style: Theme.of(context).textTheme.labelMedium?.copyWith(color: pal.accent),
            ),
            const SizedBox(height: 8),
            if (text == null)
              Text('The copy has no note on this page.', textDirection: TextDirection.ltr, style: small)
            else
              for (final para in shamelaParagraphs(text))
                Text.rich(
                  shamelaSpan(
                    para,
                    TextStyle(fontSize: size.arabicSize * 0.6, height: 1.8, color: pal.ink),
                    pal.accent,
                  ),
                  textDirection: TextDirection.rtl,
                ),
          ],
        ),
      ),
    );
  }

  @override
  Widget build(BuildContext context) {
    final pal = Palette.of(context);
    final size = Settings.of(context);
    final r = _r;
    final text = TextStyle(fontSize: size.arabicSize * 0.7, height: 1.9, color: pal.ink);
    final small = Theme.of(context).textTheme.bodySmall;
    final label = Theme.of(context).textTheme.labelMedium?.copyWith(color: pal.accent);
    // A part of the record with its name and its own page in the print: the hadith, then the commentary.
    Widget part(String key, String what, String? page) => SliverPadding(
      padding: const EdgeInsets.fromLTRB(16, 4, 16, 8),
      sliver: SliverList.list(
        children: [
          Text(what, key: ValueKey(key), textDirection: TextDirection.ltr, style: label),
          PrintScanLink(
            key: ValueKey('${key}_scan_${r.editionId}:${r.place}'),
            scan: recordScan(widget.db, r.editionId, page),
          ),
        ],
      ),
    );
    // A record with no number of the print (a heading, a chapter) is named by its pages.
    String name(CommentaryRecord x) => x.printNumber == null ? x.pages : 'No. ${x.printNumber}';
    return PinchTextSize(
      child: Scaffold(
        appBar: PageBar(title: Text(r.title, textDirection: TextDirection.ltr)),
        body: LookupArea(
          onWord: widget.onWord,
          child: CustomScrollView(
            // A view of its own for each record: one kept for the next record opens a line too low when their
            // citations differ in height.
            key: ValueKey('commentary_text_${r.editionId}:${r.place}'),
            slivers: [
              SliverPadding(
                padding: const EdgeInsets.fromLTRB(16, 8, 16, 12),
                sliver: SliverList.list(
                  children: [
                    Text(
                      r.citation,
                      key: const ValueKey('commentary_citation'),
                      textDirection: TextDirection.ltr,
                      style: small,
                    ),
                    if (r.label.isNotEmpty)
                      Padding(
                        padding: const EdgeInsets.only(top: 4),
                        child: Text(r.label, textDirection: TextDirection.ltr, style: label),
                      ),
                    if (r.matn == null)
                      PrintScanLink(
                        key: ValueKey('record_scan_${r.editionId}:${r.place}'),
                        scan: recordScan(widget.db, r.editionId, r.firstPage),
                      ),
                  ],
                ),
              ),
              if (r.matn != null) ...[
                part('commentary_matn', 'The hadith in this book', r.matnPage),
                ShamelaParagraphs(
                  paragraphs: shamelaParagraphs(r.matn!),
                  style: text,
                  accent: pal.accent,
                  firstPage: r.matnPage,
                  onNote: _note,
                  onWord: widget.onWord,
                  pageTap: _pageTap,
                ),
                const SliverToBoxAdapter(child: Divider(indent: 16, endIndent: 16, height: 24)),
                part('commentary_on_it', 'The commentary', r.firstPage),
              ],
              ShamelaParagraphs(
                paragraphs: shamelaParagraphs(r.text),
                style: text,
                accent: pal.accent,
                firstPage: r.firstPage,
                onNote: _note,
                onWord: widget.onWord,
                pageTap: _pageTap,
              ),
              SliverPadding(
                padding: const EdgeInsets.fromLTRB(16, 12, 16, 32),
                sliver: SliverToBoxAdapter(
                  child: Directionality(
                    textDirection: TextDirection.ltr,
                    child: Row(
                      children: [
                        Expanded(
                          child: Align(
                            alignment: Alignment.centerLeft,
                            child: _before == null
                                ? null
                                : TextButton.icon(
                                    key: const ValueKey('commentary_before'),
                                    onPressed: () => _go(_before!),
                                    icon: const Icon(Icons.chevron_left),
                                    label: Text(name(_before!), textDirection: TextDirection.ltr),
                                  ),
                          ),
                        ),
                        Expanded(
                          child: Align(
                            alignment: Alignment.centerRight,
                            child: _after == null
                                ? null
                                : TextButton.icon(
                                    key: const ValueKey('commentary_after'),
                                    onPressed: () => _go(_after!),
                                    iconAlignment: IconAlignment.end,
                                    icon: const Icon(Icons.chevron_right),
                                    label: Text(name(_after!), textDirection: TextDirection.ltr),
                                  ),
                          ),
                        ),
                      ],
                    ),
                  ),
                ),
              ),
            ],
          ),
        ),
      ),
    );
  }
}
