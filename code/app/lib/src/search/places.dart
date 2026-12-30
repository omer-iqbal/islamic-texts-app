/// What the search (search_screen.dart) finds for what is typed: "6:1" a verse; "6" surah 6, page 6, then the
/// hadith numbered 6 in every collection; "p 50" a page; "bukhari 6" a hadith and "baqarah 255" a verse by
/// name; any other words, the surahs and the books with that name (the user, 2026-12-26).
library;

import 'package:material_ui/material_ui.dart';

import '../app.dart';
import '../arabic.dart';
import '../content.dart';
import '../contextual/quran_open.dart';
import '../hadith.dart';
import '../hadith_shown.dart';
import '../library/library.dart';
import '../mushaf_choice/edition.dart';
import '../notes/editions.dart';
import '../search.dart';
import '../settings.dart';
import '../surah_list.dart';
import '../words/word_tags.dart';

/// A place in the app's texts, as the search lists it.
class Place {
  const Place({
    required this.key,
    required this.icon,
    required this.title,
    required this.open,
    this.detail = '',
    this.arabic = '',
    this.arabicFont = 'Hafs',
    this.english = '',
  });
  final String key, title, detail;

  /// How its Arabic and its English begin (not cut: the list shows one line of each).
  final String arabic, english;
  final String arabicFont;
  final IconData icon;

  /// Opens it over the screen of [context].
  final Future<void> Function(BuildContext context) open;
}

/// What is typed, for a search over every text.
sealed class Wanted {
  const Wanted();

  static Wanted parse(String raw, List<Surah> surahs, List<HadithCollection> collections) {
    final s = asciiDigits(raw.trim());
    final q = Query.parse(s);
    if (q is VerseQuery || q is PageQuery) return WantedQuran(q);
    // "6:", on the way to a verse
    if (RegExp(r'^(\d{1,3})\s*:$').firstMatch(s) case final m?) return WantedQuran(SurahQuery(int.parse(m[1]!)));
    if (RegExp(r'^\d{1,5}$').hasMatch(s)) return WantedNumber(int.parse(s));
    if (RegExp(r'^(\D*[^\d\s.:#])[\s.:#]*(\d{1,5})$').firstMatch(s) case final m?) {
      final name = m[1]!.trim(), n = int.parse(m[2]!);
      if (const {'surah', 'sura', surahWord}.contains(name.toLowerCase())) return WantedQuran(SurahQuery(n));
      if (name.toLowerCase() == 'hadith') return WantedHadith(collections, n);
      final hadith = [
        for (final c in collections)
          if (nameHas([c.nameAr], [c.nameEn], name)) c,
      ];
      if (hadith.isNotEmpty) return WantedHadith(hadith, n);
      final named = surahsFor(surahs, NameQuery(name));
      if (named.isNotEmpty) return WantedVerses([for (final s in named) VerseQuery(s.id, n)]);
    }
    return WantedName(s);
  }
}

/// A verse, a page or a surah.
class WantedQuran extends Wanted {
  const WantedQuran(this.query);
  final Query query;
}

/// The same ayah number in the surahs of a name.
class WantedVerses extends Wanted {
  const WantedVerses(this.verses);
  final List<VerseQuery> verses;
}

/// A number alone: a surah, a page, a hadith in every collection.
class WantedNumber extends Wanted {
  const WantedNumber(this.number);
  final int number;
}

class WantedHadith extends Wanted {
  const WantedHadith(this.collections, this.number);
  final List<HadithCollection> collections;
  final int number;
}

class WantedName extends Wanted {
  const WantedName(this.text);
  final String text;
}

/// Whether one of the names has the words of [text], in the forms search compares.
bool nameHas(List<String> arabic, List<String> latin, String text) {
  final a = arabicMatch(text), l = latinLoose(text);
  final hasArabic = RegExp('[\u0621-\u064A]').hasMatch(a);
  return hasArabic
      ? arabic.any((n) => arabicMatch(n).contains(a))
      : l.isNotEmpty && latin.any((n) => latinLoose(n).contains(l));
}

/// Finds places in [content]: [settings] say which translation a verse begins with and what a hadith hides.
class PlaceFinder {
  PlaceFinder(this.content, this.settings);
  final Content content;
  final Settings settings;

  /// The places for [raw], as they are found: first those known at once, then with each answer of a database
  /// the list so far.
  Stream<List<Place>> find(String raw) async* {
    if (raw.trim().isEmpty) {
      yield const [];
      return;
    }
    final found = <Place>[];
    switch (Wanted.parse(raw, content.surahs, content.collections)) {
      case WantedQuran(query: VerseQuery(:final surah, :final ayah)):
        found.addAll([?await _verse(surah, ayah)]);
      case WantedQuran(query: PageQuery(:final page)):
        found.addAll([?_page(page)]);
      case WantedQuran(query: SurahQuery(:final surah)):
        found.addAll([?_surah(surah)]);
      case WantedQuran():
        break;
      case WantedVerses(:final verses):
        for (final v in verses) {
          if (await _verse(v.surah, v.ayah) case final p?) {
            found.add(p);
            yield List.of(found);
          }
        }
      case WantedNumber(:final number):
        found.addAll([?_surah(number), ?_page(number)]);
        yield List.of(found);
        found.addAll(await _hadith(content.collections, number));
      case WantedHadith(:final collections, :final number):
        found.addAll(await _hadith(collections, number));
      case WantedName(:final text):
        found.addAll([for (final s in surahsFor(content.surahs, NameQuery(text))) ?_surah(s.id)]);
        yield List.of(found);
        for (final c in BookCategory.values) {
          if (!c.inBuild(content)) continue;
          final books = [
            for (final b in await libraryBooks(content, c))
              if (nameHas([b.ar], [b.title, b.by], text)) _book(b),
          ];
          if (books.isEmpty) continue;
          found.addAll(books);
          yield List.of(found);
        }
    }
    yield found;
  }

  Place? _surah(int id) {
    final s = content.surahs.where((s) => s.id == id).firstOrNull;
    if (s == null) return null;
    return Place(
      key: 'surah_$id',
      icon: Icons.menu_book_outlined,
      title: 'Surah $id \u00B7 ${s.nameLatin}',
      detail: s.nameEn,
      open: (context) => openQuran(context, content, page: content.startPage(s), surah: id),
    );
  }

  Place? _page(int page) => page < 1 || page > content.edition.pageCount
      ? null
      : Place(
          key: 'page_$page',
          icon: Icons.auto_stories_outlined,
          title: 'Page $page',
          detail: 'of the mushaf',
          open: (context) => openQuran(context, content, page: page),
        );

  Future<Place?> _verse(int surah, int ayah) async {
    final s = content.surahs.where((s) => s.id == surah).firstOrNull;
    if (s == null || ayah < 1 || ayah > s.ayahCount) return null;
    final v = await content.verse(surah, ayah);
    if (v.words.isEmpty) return null;
    // The first English translation of the Verse screen: the list's lines are left to right.
    final chosen = [
      for (final id in settings.verseTranslations)
        for (final t in v.translations)
          if (t.id == id && !t.rtl) t,
    ];
    return Place(
      key: 'verse_$surah:$ayah',
      icon: Icons.format_quote_outlined,
      title: '${s.nameLatin} $surah:$ayah',
      arabic: [
        for (final w in v.words)
          if (!w.isEnd) w.text,
      ].join(' '),
      arabicFont: v.edition == MushafEdition.indopak ? 'IndoPak' : 'Hafs',
      english: chosen.isEmpty
          ? ''
          : _oneLine(TaggedText.parse(chosen.first.text).shown.plain.replaceAll(noteMarker, '')),
      open: (context) => openQuran(context, content, page: v.page, surah: surah, ayah: ayah, mark: true),
    );
  }

  Place _book(LibraryBook b) => Place(
    key: b.key,
    icon: Icons.library_books_outlined,
    title: b.title,
    detail: b.by,
    arabic: b.ar,
    open: (context) => Navigator.of(context).push(SlideFromRight(b.screen)),
  );

  /// The hadith numbered [number] in [collections]: by the number the app gives them, or the one their copy
  /// has where that was corrected (as hadithKeysByNumber). A number in one book is listed once, at its first
  /// chain; the others follow it there. A collection numbered anew in each book (Malik) comes last.
  Future<List<Place>> _hadith(List<HadithCollection> collections, int number) async {
    final h = collections.isEmpty ? null : await content.hadith();
    if (h == null) return const [];
    final byCollection = <String, List<Place>>{for (final c in collections) c.id: []};
    final books = <(String, int)>{};
    final schemes = {for (final c in collections) hadithNumberScheme(c.id)}.expand((s) => [s, '${s}_copy']).toList();
    for (final r in await h.rawQuery(
      'SELECT x.key, x.collection, x.book_no, r.scheme, b.title_en, b.title_ar, '
      // the print's own number, where [number] is the copy's
      "(SELECT value FROM hadith_ref y WHERE y.hadith_key = x.key AND r.scheme = y.scheme || '_copy' "
      'ORDER BY y.rowid LIMIT 1) own, '
      '(SELECT substr(words, 1, $_startLength) FROM hadith_text t WHERE t.hadith_key = x.key) words, '
      '(SELECT substr(text, 1, 200) FROM hadith_translation_text e WHERE e.hadith_key = x.key '
      "AND e.translation_id NOT LIKE '%.own.%' ORDER BY e.seq LIMIT 1) english "
      'FROM hadith_ref r JOIN hadith x ON x.key = r.hadith_key '
      'LEFT JOIN hadith_book b ON b.collection = x.collection AND b.book_no = x.book_no '
      'WHERE r.value = ? AND r.scheme IN (${List.filled(schemes.length, '?').join(', ')}) '
      'AND (${[for (final _ in collections) '(x.collection = ? AND r.scheme IN (?, ?))'].join(' OR ')}) '
      'ORDER BY x.seq',
      [
        '$number',
        ...schemes,
        for (final c in collections) ...[c.id, hadithNumberScheme(c.id), '${hadithNumberScheme(c.id)}_copy'],
      ],
    )) {
      final c = collections.firstWhere((c) => c.id == r['collection']);
      final book = r['book_no'] as int, key = r['key'] as String;
      if (!books.add((c.id, book))) continue;
      final own = r['own'] as String?;
      byCollection[c.id]!.add(
        Place(
          key: 'hadith_$key',
          icon: Icons.chat_bubble_outline,
          title: '${c.nameEn} ${own ?? number}${own == null ? '' : ' (its copy has $number)'}',
          detail: (r['title_en'] as String?) ?? '',
          arabic: _hadithStart((r['words'] as String?) ?? ''),
          english: _oneLine((r['english'] as String?) ?? ''),
          open: (context) => _openHadith(context, c, book, key),
        ),
      );
    }
    const many = 3;
    return [
      for (final places in byCollection.values)
        if (places.length <= many) ...places,
      for (final places in byCollection.values)
        if (places.length > many) ...places,
    ];
  }

  /// The first words of a hadith from the start of its packed text ([HadithWord.parse]), whose last line may
  /// be cut.
  String _hadithStart(String packed) {
    final lines = packed.split('\n');
    if (packed.length >= _startLength) lines.removeLast();
    final words = [
      for (final (i, l) in lines.indexed)
        if (l.split('\t').length >= 5) HadithWord.parse(i + 1, l),
    ];
    final shown = settings.hidePrintMarks ? withoutPrintMarks(words) : words;
    return _oneLine([for (final w in shown.nonNulls) '${w.pre}${w.text}${w.post}'].join(' '));
  }

  Future<void> _openHadith(BuildContext context, HadithCollection c, int book, String key) async {
    final keys = await content.hadithKeys(c.id, book);
    if (!context.mounted || keys.isEmpty) return;
    final index = keys.indexOf(key);
    await Navigator.of(context).push(
      SlideFromRight(
        (_) => HadithScreen(
          content: content,
          collection: c,
          book: HadithBook(book, null, '', null, keys.length, null, null),
          keys: keys,
          index: index < 0 ? 0 : index,
        ),
      ),
    );
  }
}

/// How much of a hadith's packed text is read for its first words.
const _startLength = 900;

String _oneLine(String s) => s.replaceAll(RegExp(r'\s+'), ' ').trim();
