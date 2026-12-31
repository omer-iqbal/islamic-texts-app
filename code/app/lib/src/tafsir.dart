/// The tafsir works on the Verse screen (code/docs/tafsir-sources.md): a row for each work, each
/// opening the passage that explains the ayah, in the print's text as stored in data/text/tafsir.
/// The links (tafsir_ayah) are the files' own; an ayah in no passage's range shows the nearest one,
/// said so. The Quran quotations in a passage (tafsir_quote, found once by t03_tafsir_quotes.py) are
/// drawn in the accent colour, each with a label of the ayah it quotes that opens that ayah.
/// The tafsirs in English and Urdu (t04_qul_tafsir_import.py, t05_tazkir_print_import.py,
/// t06_tazkir_urdu_print_import.py) are HTML, drawn by qul_text.dart; their language is in edition.json.
library;

import 'dart:convert';

import 'package:material_ui/material_ui.dart';
import 'package:sqflite/sqflite.dart';

import 'edits/label.dart';
import 'edits/overlay.dart';
import 'lookup.dart';
import 'notes/page_span.dart';
import 'page_bar.dart';
import 'pinch.dart';
import 'print_scan.dart';
import 'qul_text.dart';
import 'settings.dart';
import 'shamela_text.dart';
import 'urdu.dart';

/// One tafsir work and what the app tells readers about its text (edition.json).
class TafsirEdition {
  const TafsirEdition(
    this.id,
    this.title,
    this.author,
    this.died,
    this.print,
    this.about, {
    this.language = 'ar',
    this.work = '',
    this.printKnown = true,
  });
  final String id, title, author, died, print;

  /// The work's name in the database ('tabari'), the same for its editions.
  final String work;
  final List<String> about;

  /// Whether [print] names a printed edition (QUL does not say which one it typed from).
  final bool printKnown;

  /// 'ar' (Shamela's text), or 'en' and 'ur' (HTML).
  final String language;

  /// 'al-Tabari, d. 310 AH (923 CE)'.
  String get authorDied => died.isEmpty ? author : '$author, d. $died';

  /// The order of the works on the screen: by the author's death.
  int get diedAh => int.tryParse(RegExp(r'\d+').stringMatch(died) ?? '') ?? 9999;
}

/// One passage of a work.
class TafsirPassage {
  const TafsirPassage(
    this.editionId,
    this.place,
    this.seq,
    this.surah,
    this.firstAyah,
    this.lastAyah,
    this._firstPage,
    this._lastPage,
    this.text,
    this.kind, {
    this.nearby = false,
    this.continued = false,
  });
  final String editionId, place, kind, text;
  final int seq, surah, firstAyah, lastAyah;

  /// The pages it starts and ends on as the app's text has them; [firstPage] and [lastPage] have the reader's
  /// correction, if one waits.
  final String? _firstPage, _lastPage;

  /// Both as one, to be corrected (PageSpan); the first alone of a passage that ends in another volume.
  String? get storedPages => PageSpan.between(_firstPage, _lastPage);
  PageSpan? get _shown => PageSpan.parse(Edits.current.pageAt(editionId, place, storedPages));
  String? get firstPage => _shown?.start ?? _firstPage;
  String? get lastPage {
    final a = PageSpan.parse(_firstPage), b = PageSpan.parse(_lastPage), shown = _shown;
    if (shown == null || a == null || b == null) return _lastPage;
    return a.volume != b.volume && shown.volume == a.volume ? _lastPage : shown.end;
  }

  /// The ayah asked for is in no passage's range: this is the nearest passage in its surah.
  final bool nearby;

  /// The ayah asked for opens its surah, and the work comments on it together with the end of the
  /// surah before (a QUL group that runs on past a surah's end): this is that passage.
  final bool continued;

  /// 'Surah 2, ayahs 255-257', 'Surah 2, introduction'.
  String get ayahs => switch (kind) {
    'surah_intro' => 'Surah $surah, introduction',
    'work_intro' => "The author's introduction",
    _ => firstAyah == lastAyah ? 'Surah $surah, ayah $firstAyah' : 'Surah $surah, ayahs $firstAyah\u2013$lastAyah',
  };

  /// 'vol. 3, pp. 5-20' from the print's pages; 'pp. 5-20' for a print in one volume.
  String get pages {
    final a = firstPage, b = lastPage;
    if (a == null) return '';
    final (va, pa) = _volPage(a);
    if (b == null || b == a) return '${_vol(va)}p. $pa';
    final (vb, pb) = _volPage(b);
    return va == vb ? '${_vol(va)}pp. $pa\u2013$pb' : '${_vol(va)}p. $pa \u2013 ${_vol(vb)}p. $pb';
  }

  /// This passage of [e] for its Verified mark: the whole of it, as stored.
  Passage passageOf(TafsirEdition e) => Passage(
    kind: tafsirKind,
    editionId: e.id,
    surah: surah,
    ayah: firstAyah,
    place: place,
    text: text,
    title: '${e.title} \u00B7 $ayahs',
    print: e.printKnown ? e.print : '',
    page: storedPages,
  );

  /// Its text, of an edition in English or Urdu.
  QulParagraphs html(BuildContext context, TafsirEdition e, {AyahOpener? onAyah}) {
    final pal = Palette.of(context), scale = Settings.of(context).englishScale, urdu = e.language == 'ur';
    return QulParagraphs(
      key: ValueKey('qul_text_$place'),
      text: text,
      style: urdu
          ? urduStyle(scale: scale, color: pal.ink)
          : TextStyle(fontSize: 17 * scale, height: 1.6, color: pal.ink),
      accent: pal.accent,
      direction: urdu ? TextDirection.rtl : TextDirection.ltr,
      onQuote: onAyah == null ? null : (s, a) => onAyah(context, s, a),
    );
  }
}

/// 'vol. 3, '; nothing for a print in one volume; 'introduction, ' for the pages a print numbers apart
/// before its first volume (the Kashshaf's preface: its volume is a word, not a number).
String _vol(String v) => v.isEmpty ? '' : (int.tryParse(v) == null ? 'introduction, ' : 'vol. $v, ');

(String, String) _volPage(String page) {
  final i = page.indexOf(':');
  return i < 0 ? ('', page) : (page.substring(0, i), page.substring(i + 1));
}

TafsirPassage _passage(Map<String, Object?> r, {bool nearby = false, bool continued = false}) => TafsirPassage(
  r['edition_id'] as String,
  r['place'] as String,
  r['seq'] as int,
  r['surah'] as int,
  r['first_ayah'] as int,
  r['last_ayah'] as int,
  r['first_page'] as String?,
  r['last_page'] as String?,
  r['text'] as String,
  r['kind'] as String,
  nearby: nearby,
  continued: continued,
);

const _passageColumns =
    'p.edition_id, p.place, p.seq, p.surah, p.first_ayah, p.last_ayah, p.first_page, '
    'p.last_page, p.text, p.kind';

/// The works in this build, by the author's death.
Future<List<TafsirEdition>> tafsirEditions(Database db) async {
  final out = <TafsirEdition>[];
  final verified = await fullyVerifiedTafsirs(db);
  final rows = await db.rawQuery('SELECT edition_id, work, title, author, print, source, about FROM tafsir_edition');
  for (final r in rows) {
    final about = jsonDecode(r['about'] as String) as Map<String, dynamic>;
    final language = about['language'] as String? ?? 'ar';
    // What tells two editions of one work apart: the language; and QUL's texts are named as QUL's,
    // since their print is not known (the user, 2026-12-24).
    final qul = (r['source'] as String).startsWith('qul-');
    final label = [
      if (rows.where((o) => o['title'] == r['title']).length > 1)
        switch (language) {
          'en' => 'English',
          'ur' => 'Urdu',
          _ => 'Arabic',
        },
      if (qul) 'QUL',
    ].join(', ');
    final work = (about['work'] as Map?)?.cast<String, dynamic>() ?? const {};
    out.add(
      TafsirEdition(
        r['edition_id'] as String,
        (label.isEmpty ? r['title'] as String : '${r['title']} ($label)') +
            (verified.contains(r['edition_id']) ? ' (verified)' : ''),
        work['author'] as String? ?? r['author'] as String,
        work['author_died'] as String? ?? '',
        r['print'] as String,
        [for (final p in about['about'] as List? ?? const []) p as String],
        language: language,
        work: r['work'] as String,
        printKnown: !qul,
      ),
    );
  }
  out.sort((a, b) => a.diedAh.compareTo(b.diedAh));
  return out;
}

/// The works whose every passage is verified (table tafsir_verification, t02_tafsir_db.py).
Future<Set<String>> fullyVerifiedTafsirs(Database db) async {
  if ((await db.rawQuery("SELECT 1 FROM sqlite_master WHERE name = 'tafsir_verification'")).isEmpty) return {};
  return {
    for (final r in await db.rawQuery(
      'SELECT v.edition_id FROM (SELECT DISTINCT edition_id, place FROM tafsir_verification) v GROUP BY v.edition_id '
      'HAVING count(*) = (SELECT count(*) FROM tafsir_passage p WHERE p.edition_id = v.edition_id)',
    ))
      r['edition_id'] as String,
  };
}

/// Each work's passages for one ayah, in the work's order (an ayah may be in two: the Kashshaf's
/// overlapping headings).
Future<Map<String, List<TafsirPassage>>> tafsirFor(Database db, int surah, int ayah) async {
  final out = <String, List<TafsirPassage>>{};
  for (final r in await db.rawQuery(
    'SELECT $_passageColumns, a.how FROM tafsir_ayah a '
    'JOIN tafsir_passage p ON p.edition_id = a.edition_id AND p.place = a.place '
    'WHERE a.surah = ? AND a.ayah = ? ORDER BY a.edition_id, p.seq',
    [surah, ayah],
  )) {
    out
        .putIfAbsent(r['edition_id'] as String, () => [])
        .add(_passage(r, nearby: r['how'] == 'nearby', continued: r['how'] == 'continued'));
  }
  return out;
}

/// The passages of one work on ayahs [first]..[last] of [surah], in its order.
Future<List<TafsirPassage>> tafsirOnAyahs(Database db, String editionId, int surah, int first, int last) async => [
  for (final r in await db.rawQuery(
    'SELECT $_passageColumns FROM tafsir_passage p WHERE p.edition_id = ?1 AND p.place IN (SELECT place FROM '
    "tafsir_ayah WHERE edition_id = ?1 AND surah = ?2 AND ayah BETWEEN ?3 AND ?4 AND how = 'passage') ORDER BY p.seq",
    [editionId, surah, first, last],
  ))
    _passage(r),
];

/// Each work's introduction to [surah] (its passage 'S:intro', what it says before the first ayah), by
/// work; a work without one is left out.
Future<Map<String, TafsirPassage>> tafsirSurahIntros(Database db, int surah) async => {
  for (final r in await db.rawQuery(
    "SELECT $_passageColumns FROM tafsir_passage p WHERE p.surah = ? AND p.kind = 'surah_intro'",
    [surah],
  ))
    r['edition_id'] as String: _passage(r),
};

/// The passage before or after [p] in its work ([step] -1 or 1), or null at either end.
Future<TafsirPassage?> tafsirStep(Database db, TafsirPassage p, int step) async {
  final r = await db.rawQuery('SELECT $_passageColumns FROM tafsir_passage p WHERE p.edition_id = ? AND p.seq = ?', [
    p.editionId,
    p.seq + step,
  ]);
  return r.isEmpty ? null : _passage(r.first);
}

/// 'vol. 3, p. 5' for a page as the texts mark it ('3:5').
String tafsirPage(String page) {
  final (v, p) = _volPage(page);
  return '${_vol(v)}p. $p';
}

/// Where a work's passage is, without its text: for the work's table of contents.
typedef TafsirPlace = ({int surah, String place, String? firstPage, String? lastPage});

/// The passage each surah of a work starts with, in the Quran's order: its introduction to the surah, or
/// its first passage. A surah that has none of its own (the work comments on it together with the
/// one before) has the passage linked to its first ayah.
Future<List<TafsirPlace>> tafsirSurahStarts(Database db, String editionId) async {
  TafsirPlace place(Map<String, Object?> r) => (
    surah: r['surah'] as int,
    place: r['place'] as String,
    firstPage: r['first_page'] as String?,
    lastPage: r['last_page'] as String?,
  );
  final out = <int, TafsirPlace>{};
  for (final r in await db.rawQuery(
    'SELECT p.surah, p.place, p.first_page, p.last_page FROM tafsir_passage p JOIN ('
    'SELECT surah s, min(seq) q FROM tafsir_passage WHERE edition_id = ?1 AND surah > 0 GROUP BY surah) m '
    'ON p.seq = m.q WHERE p.edition_id = ?1',
    [editionId],
  )) {
    out[r['surah'] as int] = place(r);
  }
  for (final r in await db.rawQuery(
    'SELECT a.surah, p.place, p.first_page, p.last_page FROM tafsir_ayah a '
    'JOIN tafsir_passage p ON p.edition_id = a.edition_id AND p.place = a.place '
    'WHERE a.edition_id = ? AND a.ayah = 1 ORDER BY p.seq',
    [editionId],
  )) {
    out.putIfAbsent(r['surah'] as int, () => place(r));
  }
  return out.values.toList()..sort((a, b) => a.surah.compareTo(b.surah));
}

/// The author's introduction to a work (its passage before the first surah: surah 0), or null when the copy
/// has none. Not asked by its kind, a column behind the text: that would read the whole work.
Future<TafsirPlace?> tafsirWorkIntro(Database db, String editionId) async {
  final r = await db.rawQuery(
    'SELECT place, first_page, last_page FROM tafsir_passage WHERE edition_id = ? AND surah = 0',
    [editionId],
  );
  if (r.isEmpty) return null;
  return (
    surah: 0,
    place: r.first['place'] as String,
    firstPage: r.first['first_page'] as String?,
    lastPage: r.first['last_page'] as String?,
  );
}

/// One passage of a work by its place ('intro', '2:intro', '2:1-5').
Future<TafsirPassage?> tafsirPassage(Database db, String editionId, String place) async {
  final r = await db.rawQuery('SELECT $_passageColumns FROM tafsir_passage p WHERE p.edition_id = ? AND p.place = ?', [
    editionId,
    place,
  ]);
  return r.isEmpty ? null : _passage(r.first);
}

/// The Quran quotations in a passage, in text order; none in a build without the table.
Future<List<ShamelaQuote>> tafsirQuotes(Database db, TafsirPassage p) async {
  try {
    return [
      for (final r in await db.rawQuery(
        'SELECT start_at, end_at, surah, ayah, to_surah, to_ayah FROM tafsir_quote '
        'WHERE edition_id = ? AND place = ? ORDER BY start_at',
        [p.editionId, p.place],
      ))
        ShamelaQuote(
          r['start_at'] as int,
          r['end_at'] as int,
          r['surah'] as int,
          r['ayah'] as int,
          r['to_surah'] as int,
          r['to_ayah'] as int,
          id: r['start_at'] as int,
        ),
    ];
  } on DatabaseException {
    return const [];
  }
}

/// What a tap on a quotation's label does: open that ayah.
typedef AyahOpener = void Function(BuildContext context, int surah, int ayah);

/// The margin notes printed on a passage's pages (the Kashshaf's), in page order.
Future<List<(String, String)>> tafsirMargins(Database db, TafsirPassage p) async {
  final out = <(String, String)>[];
  for (final page in shamelaPages(p.text, p.firstPage)) {
    final r = await db.rawQuery('SELECT text FROM tafsir_margin WHERE edition_id = ? AND place = ?', [
      p.editionId,
      'margin:$page',
    ]);
    if (r.isNotEmpty) out.add((page, r.first['text'] as String));
  }
  return out;
}

/// The Tafsir section of the Verse screen: one row per work.
class TafsirSection extends StatefulWidget {
  const TafsirSection({super.key, required this.db, required this.surah, required this.ayah, this.onWord, this.onAyah});
  final Future<Database?> db;
  final int surah, ayah;
  final WordLookup? onWord; // a word tapped or selected in a passage
  final AyahOpener? onAyah; // a quotation's label tapped in a passage

  @override
  State<TafsirSection> createState() => _TafsirSectionState();
}

class _TafsirSectionState extends State<TafsirSection> {
  Database? _db;
  List<TafsirEdition>? _editions;
  Map<String, List<TafsirPassage>> _passages = const {};

  @override
  void initState() {
    super.initState();
    _load();
  }

  Future<void> _load() async {
    final db = await widget.db;
    if (db == null) return;
    final editions = await tafsirEditions(db);
    final passages = await tafsirFor(db, widget.surah, widget.ayah);
    if (!mounted) return;
    setState(() {
      _db = db;
      _editions = editions;
      _passages = passages;
    });
  }

  @override
  Widget build(BuildContext context) {
    final editions = _editions, db = _db;
    if (editions == null || db == null || editions.isEmpty) return const SizedBox.shrink();
    final pal = Palette.of(context);
    final small = Theme.of(context).textTheme.bodySmall;
    final edits = Edits.current;
    // Left to right like the English around it, so the arrow points the way the row opens.
    return Directionality(
      textDirection: TextDirection.ltr,
      child: ListenableBuilder(
        listenable: edits,
        builder: (context, _) => Column(
          key: const ValueKey('tafsir'),
          crossAxisAlignment: CrossAxisAlignment.stretch,
          children: [
            Text(
              'Tafsir',
              textDirection: TextDirection.ltr,
              style: Theme.of(context).textTheme.labelMedium?.copyWith(color: pal.accent),
            ),
            for (final e in editions)
              for (final p in _passages[e.id] ?? const <TafsirPassage>[])
                ListTile(
                  key: ValueKey('tafsir_${e.id}_${p.place}'),
                  contentPadding: EdgeInsets.zero,
                  dense: true,
                  title: Text('${e.author} \u00B7 ${e.title}', textDirection: TextDirection.ltr),
                  subtitle: Text(
                    [
                      p.ayahs,
                      p.pages,
                      if (p.nearby) 'the nearest passage',
                      if (p.continued) 'with the end of the surah before',
                      if (edits.stateAt(tafsirKind, e.id, p.place).verified != null) 'verified',
                    ].where((s) => s.isNotEmpty).join(' \u00B7 '),
                    textDirection: TextDirection.ltr,
                    style: small,
                  ),
                  trailing: const Icon(Icons.chevron_right),
                  onTap: () => Navigator.of(context).push(
                    MaterialPageRoute<void>(
                      builder: (_) =>
                          TafsirScreen(db: db, edition: e, passage: p, onWord: widget.onWord, onAyah: widget.onAyah),
                    ),
                  ),
                ),
            const SizedBox(height: 12),
          ],
        ),
      ),
    );
  }
}

/// One passage of one work, with the previous and next passage a tap away.
class TafsirScreen extends StatefulWidget {
  const TafsirScreen({
    super.key,
    required this.db,
    required this.edition,
    required this.passage,
    this.onWord,
    this.onAyah,
  });
  final Database db;
  final TafsirEdition edition;
  final TafsirPassage passage;
  final WordLookup? onWord;
  final AyahOpener? onAyah;

  @override
  State<TafsirScreen> createState() => _TafsirScreenState();
}

class _TafsirScreenState extends State<TafsirScreen> {
  late TafsirPassage _p = widget.passage;
  TafsirPassage? _before, _after;
  List<(String, String)> _margins = const [];
  List<ShamelaQuote> _quotes = const [];

  /// The scan of the printed page the passage starts on (print_scan, t07_tafsir_scans.py).
  late Future<PrintScan?> _scan = _scanOf(_p);

  /// The whole print's scans, for the page marks in the text.
  PrintScans? _scans;
  final _scroll = ScrollController();

  Future<PrintScan?> _scanOf(TafsirPassage p) => recordScan(widget.db, p.editionId, p.firstPage);

  VoidCallback? _pageTap(String page) {
    final s = _scans?.at(page);
    return s == null ? null : () => openScan(context, s);
  }

  @override
  void initState() {
    super.initState();
    _edits.addListener(_edited);
    _around();
    PrintScans.of(widget.db, widget.edition.id).then((s) {
      if (mounted) setState(() => _scans = s);
    });
  }

  /// A corrected page shows at once, and its scan opens.
  late final _edits = Edits.current;
  void _edited() {
    if (!mounted) return;
    setState(() {
      _scan = _scanOf(_p);
    });
  }

  @override
  void dispose() {
    _edits.removeListener(_edited);
    _scroll.dispose();
    super.dispose();
  }

  Future<void> _around() async {
    final p = _p;
    final before = await tafsirStep(widget.db, p, -1);
    final after = await tafsirStep(widget.db, p, 1);
    final margins = await tafsirMargins(widget.db, p);
    final quotes = await tafsirQuotes(widget.db, p);
    if (!mounted || p != _p) return;
    setState(() {
      _before = before;
      _after = after;
      _margins = margins;
      _quotes = quotes;
    });
  }

  void _go(TafsirPassage p) {
    setState(() {
      _p = p;
      _scan = _scanOf(p);
      _before = _after = null;
      _margins = const [];
      _quotes = const [];
    });
    if (_scroll.hasClients) _scroll.jumpTo(0);
    _around();
  }

  @override
  Widget build(BuildContext context) => EdgeTaps(child: _page(context));

  Widget _page(BuildContext context) {
    final pal = Palette.of(context);
    final size = Settings.of(context);
    final e = widget.edition, p = _p;
    final text = TextStyle(fontSize: size.arabicSize * 0.7, height: 1.9, color: pal.ink);
    final note = text.copyWith(fontSize: size.arabicSize * 0.55);
    final small = Theme.of(context).textTheme.bodySmall;
    final label = Theme.of(context).textTheme.labelMedium?.copyWith(color: pal.accent);
    final passage = p.passageOf(e);
    return PinchTextSize(
      child: Scaffold(
        appBar: PageBar(title: Text(e.author, textDirection: TextDirection.ltr)),
        body: LookupArea(
          onWord: widget.onWord,
          child: CustomScrollView(
            key: const ValueKey('tafsir_text'),
            controller: _scroll,
            slivers: [
              SliverPadding(
                padding: const EdgeInsets.fromLTRB(16, 8, 16, 12),
                sliver: SliverList.list(
                  children: [
                    PassageHeader(
                      passage: passage,
                      label: Text(
                        e.title,
                        textDirection: TextDirection.ltr,
                        style: Theme.of(context).textTheme.titleSmall,
                      ),
                    ),
                    Text(
                      [p.ayahs, p.pages].where((s) => s.isNotEmpty).join(' \u00B7 '),
                      key: const ValueKey('tafsir_place'),
                      textDirection: TextDirection.ltr,
                      style: small,
                    ),
                    PrintScanLink(key: ValueKey('tafsir_scan_${p.editionId}:${p.place}'), scan: _scan),
                    if (p.continued)
                      Padding(
                        padding: const EdgeInsets.only(top: 6),
                        child: Text(
                          'This work comments on the first ayahs of this surah together with the end of the surah '
                          'before; this is that comment.',
                          key: const ValueKey('tafsir_continued'),
                          textDirection: TextDirection.ltr,
                          style: small?.copyWith(fontStyle: FontStyle.italic),
                        ),
                      ),
                    if (p.nearby)
                      Padding(
                        padding: const EdgeInsets.only(top: 6),
                        child: Text(
                          'This work has no passage for this ayah; this is the nearest one in its surah.',
                          textDirection: TextDirection.ltr,
                          style: small?.copyWith(fontStyle: FontStyle.italic),
                        ),
                      ),
                  ],
                ),
              ),
              if (e.language != 'ar')
                p.html(context, e, onAyah: widget.onAyah)
              // The editors' footnotes were not imported (edition.json, left_out): their markers lead nowhere.
              else
                ShamelaParagraphs(
                  paragraphs: shamelaParagraphs(p.text),
                  style: text,
                  accent: pal.accent,
                  markers: false,
                  onWord: widget.onWord,
                  quotes: shamelaQuotesBy(p.text, _quotes),
                  pageTap: _pageTap,
                  onQuote: widget.onAyah == null ? null : (q) => widget.onAyah!(context, q.surah, q.ayah),
                ),
              if (_margins.isNotEmpty) ...[
                SliverPadding(
                  padding: const EdgeInsets.fromLTRB(16, 16, 16, 4),
                  sliver: SliverToBoxAdapter(
                    child: Text(
                      'In the margin of these pages: al-Intisaf (Ibn al-Munayyir), al-Kafi al-Shaf (Ibn Hajar) '
                      "and al-Marzuqi's notes",
                      key: const ValueKey('tafsir_margins'),
                      textDirection: TextDirection.ltr,
                      style: label,
                    ),
                  ),
                ),
                for (final (page, m) in _margins) ...[
                  SliverPadding(
                    padding: const EdgeInsets.fromLTRB(16, 6, 16, 2),
                    sliver: SliverToBoxAdapter(
                      child: Text(
                        '${_vol(_volPage(page).$1)}p. ${_volPage(page).$2}',
                        textDirection: TextDirection.ltr,
                        style: small,
                      ),
                    ),
                  ),
                  ShamelaParagraphs(
                    paragraphs: shamelaParagraphs(m),
                    style: note,
                    accent: pal.accent,
                    markers: false,
                    onWord: widget.onWord,
                  ),
                ],
              ],
              SliverPadding(
                padding: const EdgeInsets.fromLTRB(16, 12, 16, 0),
                sliver: SliverToBoxAdapter(child: VerifyAtEnd(passage)),
              ),
              SliverPadding(
                padding: const EdgeInsets.fromLTRB(16, 12, 16, 8),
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
                                    key: const ValueKey('tafsir_before'),
                                    onPressed: () => _go(_before!),
                                    icon: const Icon(Icons.chevron_left),
                                    label: Text(_before!.ayahs, textDirection: TextDirection.ltr, maxLines: 2),
                                  ),
                          ),
                        ),
                        Expanded(
                          child: Align(
                            alignment: Alignment.centerRight,
                            child: _after == null
                                ? null
                                : TextButton.icon(
                                    key: const ValueKey('tafsir_after'),
                                    onPressed: () => _go(_after!),
                                    iconAlignment: IconAlignment.end,
                                    icon: const Icon(Icons.chevron_right),
                                    label: Text(_after!.ayahs, textDirection: TextDirection.ltr, maxLines: 2),
                                  ),
                          ),
                        ),
                      ],
                    ),
                  ),
                ),
              ),
              SliverPadding(
                padding: const EdgeInsets.fromLTRB(16, 4, 16, 32),
                sliver: SliverToBoxAdapter(
                  child: ExpansionTile(
                    key: const ValueKey('tafsir_about'),
                    tilePadding: EdgeInsets.zero,
                    title: Text('About this text', textDirection: TextDirection.ltr, style: label),
                    children: [
                      Text(e.authorDied, textDirection: TextDirection.ltr, style: small),
                      Text(e.print, textDirection: TextDirection.ltr, style: small),
                      for (final a in e.about)
                        Padding(
                          padding: const EdgeInsets.only(top: 8),
                          child: Text(a, textDirection: TextDirection.ltr, style: small),
                        ),
                    ],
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
