import 'package:material_ui/material_ui.dart';
import 'package:sqflite/sqflite.dart';

import 'content.dart';
import 'hadith.dart';
import 'hadith_shown.dart';
import 'settings.dart';
import 'surah_art.dart';

/// A chapter (baab) of a book (kitab), as the index lists it.
class HadithChapter {
  const HadithChapter(
    this.chapterNo,
    this.number,
    this.titleAr,
    this.index,
    this.count,
    this.first,
    this.last, {
    this.hasText = false,
    this.marginAr = '',
    this.marks = const [],
  });
  final int chapterNo, count;

  /// The footnote marks its heading cites ([headingMarks]: Musnad Ahmad's): the list leaves them out.
  final List<String> marks;

  /// A heading the print gives only in its notes, not its text (the OpenITI copy's words; issue 98).
  final String marginAr;

  /// The print gives text under its title (hadith_chapter.intro_ar): verses, a statement, an
  /// introduction. A chapter with text and no hadith opens a page of its own.
  final bool hasText;

  /// Where its first hadith is in the book's hadith (as [Content.hadithKeys] lists them);
  /// null when the chapter has no hadith of its own (a title, a verse or a note only).
  final int? index;
  final String? number, first, last; // first, last: its first and last hadith numbers
  final String titleAr;

  /// [chapters]: (chapter_no, number, title) in the order of the print; [hadith]: the
  /// book's hadith in reading order as (chapter_no, hadith number or null); [withText]: the
  /// chapters with text of their own; [margins]: the headings the print gives only in its notes.
  /// A chapter gets the position of its first hadith, its count and its number range.
  static List<HadithChapter> place(
    List<(int, String?, String)> chapters,
    List<(int, String?)> hadith, {
    Set<int> withText = const {},
    Map<int, String> margins = const {},
    Map<int, List<String>> marks = const {},
  }) {
    final index = <int, int>{}, count = <int, int>{};
    final range = <int, (String, String)>{};
    for (var i = 0; i < hadith.length; i++) {
      final (c, v) = hadith[i];
      index.putIfAbsent(c, () => i);
      count[c] = (count[c] ?? 0) + 1;
      if (v != null) range[c] = (range[c]?.$1 ?? v, v);
    }
    return [
      for (final (c, number, title) in chapters)
        HadithChapter(
          c,
          number,
          title,
          index[c],
          count[c] ?? 0,
          range[c]?.$1,
          range[c]?.$2,
          hasText: withText.contains(c),
          marginAr: margins[c] ?? '',
          marks: marks[c] ?? const [],
        ),
    ];
  }

  /// The chapters of one book from the hadith database [h], numbered by [scheme]: the print's
  /// own numbers only (the user, 2026-12-23). One row per hadith, in the order the reader
  /// lists them ([Content.hadithKeys]): a hadith with two numbers must not count twice, or
  /// every chapter after it opens late. A chapter whose hadith the import put in a neighbouring book (27 in Bukhari) is
  /// listed under that book too.
  static Future<List<HadithChapter>> query(DatabaseExecutor h, String scheme, String collection, int bookNo) async {
    const number = 'SELECT value FROM hadith_ref WHERE hadith_key = x.key AND scheme = ? ORDER BY rowid LIMIT 1';
    final hadithRows = [
      for (final r in await h.rawQuery(
        'SELECT x.chapter_no, ($number) v FROM hadith x '
        'WHERE x.collection = ? AND x.book_no = ? ORDER BY x.seq',
        [scheme, collection, bookNo],
      ))
        (r['chapter_no'] as int, (r['v'] as String?)?.split('.').first),
    ];
    final withHadith = {for (final (c, _) in hadithRows) c};
    final withText = <int>{};
    final margins = <int, String>{};
    final chapters = <(int, String?, String)>[];
    for (final r in await h.rawQuery(
      "SELECT chapter_no, book_no, number, title_ar, intro_ar <> '' has_text, margin_ar FROM hadith_chapter "
      'WHERE collection = ? ORDER BY seq', // the print's order: a heading the copy adds is numbered last (issue 101)
      [collection],
    )) {
      final c = r['chapter_no'] as int;
      if (r['book_no'] != bookNo && !withHadith.contains(c)) continue;
      chapters.add((c, r['number'] as String?, hidePrintMarks(r['title_ar'] as String)));
      if (r['has_text'] == 1) withText.add(c);
      if (r['margin_ar'] case final String m when m.isNotEmpty) margins[c] = hidePrintMarks(m);
    }
    return place(
      chapters,
      hadithRows,
      withText: withText,
      margins: margins,
      marks: await headingMarks(h, collection, 'chapter'),
    );
  }
}

/// The hadith a reference by [number] names, in reading order (issue 97): the number the app gives them
/// ([hadithNumberScheme]) or, where that was corrected, the number their copy has there (Muslim 4575 finds
/// the hadith now numbered 2575, as Shamela's copy and the print have it). A number names every chain of
/// its hadith. Arabic-Indic digits are read as digits.
Future<List<String>> hadithKeysByNumber(DatabaseExecutor h, String collection, String number) async {
  final scheme = hadithNumberScheme(collection);
  final n = number.trim().replaceAllMapped(RegExp('[\u0660-\u0669]'), (m) => '${m[0]!.codeUnitAt(0) - 0x660}');
  return [
    for (final r in await h.rawQuery(
      'SELECT DISTINCT x.key, x.seq FROM hadith_ref r JOIN hadith x ON x.key = r.hadith_key '
      'WHERE x.collection = ? AND r.scheme IN (?, ?) AND r.value = ? ORDER BY x.seq',
      [collection, scheme, '${scheme}_copy', n],
    ))
      r['key'] as String,
  ];
}

extension HadithIndex on Content {
  /// The hadith a reference by [number] names ([hadithKeysByNumber]).
  Future<List<String>> hadithByNumber(String collection, String number) async =>
      hadithKeysByNumber((await hadith())!, collection, number);

  /// The chapters (baab) of one book, in the order of the print (see [HadithChapter.query]).
  Future<List<HadithChapter>> hadithChapters(String collection, int bookNo) async =>
      HadithChapter.query((await hadith())!, hadithNumberScheme(collection), collection, bookNo);
}

/// The books of a collection. Tapping a book opens it at its first hadith; its arrow
/// lists its chapters (baab), and tapping one opens the book at the chapter's first hadith,
/// or, for a chapter with text and no hadith of its own, the chapter's own page.
class BookIndex extends StatefulWidget {
  const BookIndex({super.key, required this.books, required this.chapters, required this.onOpen, this.onOpenChapter});
  final List<HadithBook> books;
  final Future<List<HadithChapter>> Function(HadithBook book) chapters;

  /// Opens [book] at the hadith at [index] in its list.
  final void Function(HadithBook book, int index) onOpen;

  /// Opens the page of a chapter that has text but no hadith ([HadithChapter.hasText]).
  final void Function(HadithBook book, HadithChapter chapter)? onOpenChapter;

  @override
  State<BookIndex> createState() => _BookIndexState();
}

class _BookIndexState extends State<BookIndex> {
  final Set<int> _expanded = {};
  final Map<int, List<HadithChapter>> _chapters = {};
  final Map<int, Object> _errors = {};

  void _toggle(HadithBook b) {
    setState(() => _expanded.contains(b.bookNo) ? _expanded.remove(b.bookNo) : _expanded.add(b.bookNo));
    if (_chapters.containsKey(b.bookNo)) return;
    _errors.remove(b.bookNo);
    widget
        .chapters(b)
        .then(
          (c) => mounted ? setState(() => _chapters[b.bookNo] = c) : null,
          onError: (Object e) => mounted ? setState(() => _errors[b.bookNo] = e) : null,
        );
  }

  @override
  Widget build(BuildContext context) {
    // one flat list (books, and the chapters of the open ones), so a long book stays lazy
    final items = <Widget Function(BuildContext)>[];
    for (final b in widget.books) {
      items.add((c) => _book(c, b));
      if (!_expanded.contains(b.bookNo)) continue;
      final chapters = _chapters[b.bookNo];
      if (_errors[b.bookNo] case final e?) {
        items.add(
          (_) => Padding(
            padding: const EdgeInsets.all(14),
            child: Text('$e', textDirection: TextDirection.ltr),
          ),
        );
      } else if (chapters == null) {
        items.add(
          (_) => const Padding(
            padding: EdgeInsets.all(14),
            child: Center(child: SizedBox.square(dimension: 24, child: CircularProgressIndicator())),
          ),
        );
      } else {
        String? last; // the number of the last numbered chapter so far
        for (final ch in chapters) {
          // a heading the print leaves unnumbered inside a numbered book (Muslim's "* baab")
          final after = ch.number == null && ch.titleAr.isNotEmpty ? last : null;
          items.add((c) => _chapter(c, b, ch, after));
          if (ch.number case final n? when n.isNotEmpty) last = n;
        }
      }
    }
    return ListView.separated(
      key: const ValueKey('books'),
      itemCount: items.length,
      separatorBuilder: (_, _) => const Divider(height: 1),
      itemBuilder: (context, i) => items[i](context),
    );
  }

  Widget _book(BuildContext context, HadithBook b) {
    final theme = Theme.of(context).textTheme;
    final ar = Settings.of(context).arabicScale;
    final open = _expanded.contains(b.bookNo);
    return InkWell(
      key: ValueKey('book_${b.bookNo}'),
      onTap: () => widget.onOpen(b, 0),
      child: Padding(
        padding: const EdgeInsetsDirectional.only(start: 14, top: 10, bottom: 10, end: 2),
        child: Row(
          children: [
            // the print's own book number (Muslim's Iman is 1; its introduction has none, nor has Ibn Majah's
            // preface, sunnah.com's book 0: the user, 2026-12-27)
            if (int.tryParse(b.number ?? '') case final n? when n > 0)
              SurahNumber(n)
            else
              const SizedBox.square(dimension: 36),
            const SizedBox(width: 14),
            Expanded(
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.start,
                children: [
                  if (listTitle(b.titleAr, marks: b.marks) case final t when t.isNotEmpty)
                    Text.rich(
                      hafsSpan(t, TextStyle(fontSize: 22 * ar, height: 1.6)),
                      key: ValueKey('book_title_${b.bookNo}'),
                    ),
                  // English reads from the left edge, under the Arabic on the right
                  _english([if (b.titleEn != null) b.titleEn!, _count(b.count, b.first, b.last)], theme),
                ],
              ),
            ),
            IconButton(
              key: ValueKey('chapters_${b.bookNo}'),
              tooltip: open ? 'Hide the chapters (baab)' : 'Show the chapters (baab)',
              icon: Icon(open ? Icons.expand_less : Icons.expand_more),
              onPressed: () => _toggle(b),
            ),
          ],
        ),
      ),
    );
  }

  /// [after]: for a chapter the print leaves unnumbered, the number of the chapter it follows.
  Widget _chapter(BuildContext context, HadithBook b, HadithChapter ch, String? after) {
    final theme = Theme.of(context).textTheme;
    final ar = Settings.of(context).arabicScale;
    final index = ch.index;
    final openText = widget.onOpenChapter;
    final textOnly = index == null && ch.hasText && openText != null;
    final faint = index == null && !textOnly ? Theme.of(context).disabledColor : null;
    final title = listTitle(ch.titleAr, marks: ch.marks), margin = listTitle(ch.marginAr, marks: ch.marks);
    return InkWell(
      key: ValueKey('chapter_${ch.chapterNo}'),
      onTap: index != null
          ? () => widget.onOpen(b, index)
          : textOnly
          ? () => openText(b, ch)
          : null,
      child: Padding(
        // under the book's title: past its number, and short of its arrow
        padding: const EdgeInsetsDirectional.only(start: 64, top: 8, bottom: 8, end: 50),
        child: Column(
          crossAxisAlignment: CrossAxisAlignment.start,
          children: [
            Text.rich(
              hafsSpan(
                title.isNotEmpty
                    ? title
                    : margin.isNotEmpty
                    ? margin
                    : '\u0628\u0627\u0628',
                TextStyle(
                  fontSize: 19 * ar,
                  height: 1.6,
                  color: faint ?? (title.isEmpty && margin.isNotEmpty ? theme.bodySmall?.color : null),
                ),
              ),
              key: ValueKey('chapter_title_${ch.chapterNo}'),
              maxLines: 3,
              overflow: TextOverflow.ellipsis,
            ),
            _english([
              [
                if (ch.number != null && ch.number!.isNotEmpty) 'Baab ${ch.number}',
                if (title.isEmpty && margin.isNotEmpty) "heading in the print's notes only",
                if (after != null) 'Unnumbered, after Baab $after',
                index != null
                    ? _count(ch.count, ch.first, ch.last)
                    : ch.hasText
                    ? 'Text only, no hadith'
                    : 'no hadith of its own',
              ].join(' \u00B7 '),
            ], theme),
          ],
        ),
      ),
    );
  }

  static String _count(int n, String? first, String? last) {
    final range = first == null ? '' : (first == last ? first : '$first\u2013$last');
    return '$n hadith${range.isEmpty ? '' : ' \u00B7 $range'}';
  }

  static Widget _english(List<String> lines, TextTheme theme) => Align(
    alignment: Alignment.centerLeft,
    child: Text(
      lines.join('\n'),
      textDirection: TextDirection.ltr,
      textAlign: TextAlign.left,
      style: theme.bodySmall?.copyWith(height: 1.35),
    ),
  );
}
