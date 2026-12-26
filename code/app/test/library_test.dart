/// The Library by categories (lib/src/library/): the home screen's tiles, each category's books, a tafsir
/// and a hadith commentary read as books. The works and their words are made up.
library;

import 'dart:io';

import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:mushaf_study/src/commentary.dart';
import 'package:mushaf_study/src/content.dart';
import 'package:mushaf_study/src/home.dart';
import 'package:mushaf_study/src/library/sharh_book.dart';
import 'package:mushaf_study/src/library/tafsir_book.dart';
import 'package:mushaf_study/src/library/titles.dart';
import 'package:mushaf_study/src/rijal/rijal.dart';
import 'package:mushaf_study/src/rijal/rijal_screens.dart';
import 'package:mushaf_study/src/settings.dart';
import 'package:mushaf_study/src/tafsir.dart';
import 'package:path/path.dart' as p;
import 'package:shared_preferences/shared_preferences.dart';
import 'package:sqflite_common_ffi/sqflite_ffi.dart';

import 'commentary_test.dart' as sharh;
import 'mushaf_choice_test.dart' as base;
import 'notes_test.dart' as notes;
import 'tafsir_test.dart' as tafsirs;

/// The collection of the made-up commentary: hadith 1 and 2 in its first book, 4, 6 and 7 in its second.
Future<Database> hadithDb(String path) async {
  final h = await databaseFactoryFfiNoIsolate.openDatabase(path);
  await h.execute('CREATE TABLE hadith (key TEXT, collection TEXT, seq INT, book_no INT)');
  await h.execute('CREATE TABLE hadith_ref (hadith_key TEXT, scheme TEXT, value TEXT)');
  await h.execute('CREATE TABLE hadith_book (collection TEXT, book_no INT, number TEXT, title_ar TEXT, title_en TEXT)');
  for (final (n, book) in [(1, 1), (2, 1), (4, 2), (6, 2), (7, 2)]) {
    await h.insert('hadith', {'key': 'bukhari:$n', 'collection': 'bukhari', 'seq': n, 'book_no': book});
  }
  for (final n in [1, 2]) {
    await h.insert('hadith_book', {
      'collection': 'bukhari',
      'book_no': n,
      'number': '$n',
      'title_ar': 'KITAB $n${n == 2 ? '\u061F' : ''}',
      'title_en': 'Book $n',
    });
  }
  return h;
}

void main() {
  group('where the books of a commentary begin', () {
    bool none(int seq) => false;

    test('at the heading, whatever is linked before it (numbers in an introduction)', () {
      expect(sharhStarts([1, 2], {1: 527, 2: 674}, [(8, 1), (398, 2), (530, 1), (675, 2)], none), [(1, 527), (2, 674)]);
    });

    test('without a heading, at its first hadith after the book before, with the headings just above it', () {
      expect(sharhStarts([1, 2, 3], {1: 10, 3: 40}, [(5, 2), (11, 1), (22, 2), (41, 3)], {20, 21, 30}.contains), [
        (1, 10),
        (2, 20),
        (3, 40),
      ]);
    });

    test('a book with no record is left out; a hadith beyond the next heading does not start its book', () {
      expect(sharhStarts([1, 2, 3], {1: 1, 3: 5}, [(2, 1), (9, 2)], none), [(1, 1), (3, 5)]);
    });
  });

  group('screens', () {
    late Directory dir;
    late Database db, hadith, commentary, tafsir, rijal;
    late Settings settings;
    late Content content;

    setUp(() async {
      SharedPreferences.setMockInitialValues({});
      settings = await Settings.load();
      dir = await Directory.systemTemp.createTemp('library_test');
      db = await notes.makeDb();
      hadith = await hadithDb(p.join(dir.path, 'hadith.sqlite'));
      commentary = await sharh.commentaryDb();
      await commentary.insert('hadith_commentary', {
        'key': '${sharh.ed}:vol:1',
        'edition_id': sharh.ed,
        'collection': 'bukhari',
        'place': 'vol:1',
        'seq': 0,
        'linked_by': 'volume',
        'first_page': '1:None',
        'last_page': '1:7',
        'text': '<page n="1:None"/>FOREWORD \u0662 WORDS',
      });
      tafsir = await tafsirs.tafsirDb();
      await tafsir.insert('tafsir_passage', {
        'edition_id': 'a',
        'place': 'intro',
        'seq': 0,
        'surah': 0,
        'first_ayah': 0,
        'last_ayah': 0,
        'first_page': 'P:1',
        'last_page': '1:1',
        'text': 'PREFACE WORDS',
        'kind': 'work_intro',
      });
      rijal = await databaseFactoryFfiNoIsolate.openDatabase(inMemoryDatabasePath);
      await rijal.execute(
        'CREATE TABLE rijal_edition (edition_id TEXT, book TEXT, title TEXT, author TEXT, editor TEXT, cite_as TEXT)',
      );
      await rijal.execute("INSERT INTO rijal_edition VALUES ('x:1', 'x', 'Book X', 'Author X', 'Editor X', 'c')");
      Rijal.debugOpened = Future.value(Rijal(rijal));
      content = await Content.forTest(
        db,
        await SharedPreferences.getInstance(),
        base.surahs,
        hadith: hadith,
        tafsir: tafsir,
        commentary: commentary,
        collections: const [HadithCollection('bukhari', 'BUKHARI AR', 'Sahih al-Bukhari')],
      );
      content.files = {...content.files, 'rijal.sqlite'};
    });
    tearDown(() async {
      Rijal.debugOpened = null;
      for (final d in [hadith, commentary, tafsir, rijal, db]) {
        await d.close();
      }
      await dir.delete(recursive: true);
    });

    // The databases are read for real (sqflite_ffi): let them answer, then draw.
    Future<void> settle(WidgetTester tester) async {
      for (var i = 0; i < 4; i++) {
        await tester.runAsync(() => Future<void>.delayed(const Duration(milliseconds: 40)));
        await tester.pump();
        await tester.pump(const Duration(milliseconds: 400));
      }
    }

    Future<void> pump(WidgetTester tester, Widget home) async {
      tester.view.physicalSize = const Size(500, 2000);
      tester.view.devicePixelRatio = 1;
      addTearDown(tester.view.reset);
      await tester.pumpWidget(
        SettingsScope(
          settings: settings,
          child: MaterialApp(
            theme: themeFor(Palette.light, Brightness.light),
            builder: (context, child) => Directionality(textDirection: TextDirection.rtl, child: child!),
            home: home,
          ),
        ),
      );
      await settle(tester);
    }

    Future<void> tap(WidgetTester tester, String key) async {
      await tester.tap(find.byKey(ValueKey(key)));
      await settle(tester);
    }

    // The font of the span whose text is exactly [text].
    String? font(WidgetTester tester, String text) {
      String? out;
      for (final t in tester.widgetList<RichText>(find.byType(RichText))) {
        void visit(InlineSpan s, TextStyle? above) {
          if (s is! TextSpan) return;
          final style = above?.merge(s.style) ?? s.style;
          if (s.text == text) out = style?.fontFamily ?? 'default';
          for (final c in s.children ?? const <InlineSpan>[]) {
            visit(c, style);
          }
        }

        visit(t.text, null);
      }
      return out;
    }

    List<String> tiles(WidgetTester tester, String prefix) => [
      for (final c in tester.widgetList<Card>(find.byType(Card)))
        if ((c.key as ValueKey?)?.value case final String k when k.startsWith(prefix)) k,
    ];

    testWidgets('home: the Quran, a tile for each category, none of its books, then the study', (tester) async {
      await pump(tester, HomeScreen(content: content));
      expect(tiles(tester, 'home_'), [
        'home_quran',
        'home_category_tafasir',
        'home_category_hadith',
        'home_category_shuruh',
        'home_category_rijal',
        'home_study',
      ]);
      for (final name in ['Tafasir', 'Hadith', 'Shuruh al-Hadith', "'Ilm al-Rijal"]) {
        expect(find.text(name), findsOneWidget);
      }
      for (final t in tester.widgetList<Text>(find.byType(Text))) {
        expect(t.data ?? '', isNot(matches(RegExp('[\u0600-\u06FF]'))), reason: 'the interface is English');
      }
    });

    testWidgets('home: a category this build has no books of is not shown', (tester) async {
      content.files = {'tafsir.sqlite'};
      await pump(tester, HomeScreen(content: content));
      expect(tiles(tester, 'home_category_'), ['home_category_tafasir', 'home_category_hadith']);
    });

    testWidgets('each category lists its books and opens them', (tester) async {
      await pump(tester, HomeScreen(content: content));
      await tap(tester, 'home_category_tafasir');
      expect(tiles(tester, 'book_'), ['book_b', 'book_a'], reason: 'by the death of their authors');
      expect(find.text('Author A, d. 900 AH'), findsOneWidget);
      await tap(tester, 'close');

      await tap(tester, 'home_category_hadith');
      expect(find.text('Sahih al-Bukhari'), findsOneWidget);
      await tap(tester, 'home_bukhari');
      expect(find.text('KITAB 1'), findsOneWidget);
      await tap(tester, 'close');
      await tap(tester, 'close');

      await tap(tester, 'home_category_shuruh');
      expect(find.text('Work F'), findsOneWidget);
      await tap(tester, 'close');

      await tap(tester, 'home_category_rijal');
      expect(find.text('Author X, ed. Editor X'), findsOneWidget);
      expect(find.byKey(const ValueKey('home_rijal_x')), findsOneWidget);
      expect(find.byType(RijalBookScreen), findsNothing);
    });

    testWidgets("a tafsir as a book: the author's introduction, the surahs, and an ayah's passage", (tester) async {
      final a = (await tester.runAsync(() => tafsirEditions(tafsir)))!.firstWhere((e) => e.id == 'a');
      await pump(tester, TafsirBookScreen(content: content, db: tafsir, edition: a));
      expect(find.text("The author's introduction"), findsOneWidget);
      expect(find.text('introduction, p. 1'), findsOneWidget, reason: 'a page the print numbers apart');
      expect(find.byKey(const ValueKey('tafsir_book_1')), findsOneWidget);

      await tap(tester, 'tafsir_book_intro');
      expect(find.byType(TafsirScreen), findsOneWidget);
      expect(find.textContaining('PREFACE WORDS', findRichText: true), findsOneWidget);
      // On from the preface: the work's introduction to its first surah.
      await tap(tester, 'tafsir_after');
      expect(find.textContaining('A INTRO', findRichText: true), findsOneWidget);
      await tester.pageBack();
      await settle(tester);

      await tap(tester, 'tafsir_book_2');
      expect(find.textContaining('A FOURTH', findRichText: true), findsOneWidget);
      await tester.pageBack();
      await settle(tester);

      Future<void> search(String s) async {
        await tester.enterText(find.byKey(const ValueKey('tafsir_book_search')), s);
        await tester.testTextInput.receiveAction(TextInputAction.go);
        await settle(tester);
      }

      await search('1:2');
      expect(find.textContaining('A FIRST', findRichText: true), findsOneWidget);
      await tester.pageBack();
      await settle(tester);
      await search('1:99');
      expect(find.byType(TafsirScreen), findsNothing);
      expect(find.text('There is no such ayah.'), findsOneWidget);
    });

    testWidgets('a tafsir without an introduction, and a surah with no passage of its own', (tester) async {
      final b = (await tester.runAsync(() => tafsirEditions(tafsir)))!.firstWhere((e) => e.id == 'b');
      final starts = (await tester.runAsync(() => tafsirSurahStarts(tafsir, 'b')))!;
      expect([for (final s in starts) (s.surah, s.place)], [(1, '1:1'), (2, '1:2')], reason: '2:1 is linked to 1:2');
      await pump(tester, TafsirBookScreen(content: content, db: tafsir, edition: b));
      expect(find.byKey(const ValueKey('tafsir_book_intro')), findsNothing);
    });

    testWidgets('a hadith given apart from its commentary: one line in the list, both on its screen', (tester) async {
      final e = await tester.runAsync(() async {
        await sharh.addMatn(commentary);
        return (await sharhEditions(commentary)).single;
      });
      final parts = (await tester.runAsync(() => sharhParts(content, commentary, e!)))!;
      expect([for (final x in parts) (x.book?.bookNo, x.from, x.to)], [(null, 0, 0), (1, 1, 3), (2, 4, 8)]);
      await pump(tester, SharhPartScreen(content: content, db: commentary, edition: e!, part: parts.last));
      expect(find.byKey(const ValueKey('sharh_matn:6')), findsNothing);
      expect(find.text('MATN SIX', findRichText: true), findsOneWidget, reason: 'its first words are the hadith');
      await tap(tester, 'sharh_6');
      expect(find.text('The hadith in this book'), findsOneWidget);
      expect(find.text('SHARH SIX', findRichText: true), findsOneWidget);
    });

    testWidgets('a hadith commentary as a book: its front matter, its books, their records', (tester) async {
      final e = (await tester.runAsync(() => sharhEditions(commentary)))!.single;
      expect(e.diedAh, 852);
      final parts = (await tester.runAsync(() => sharhParts(content, commentary, e)))!;
      expect([for (final x in parts) (x.book?.bookNo, x.from, x.to)], [(null, 0, 0), (1, 1, 3), (2, 4, 4)]);

      await pump(tester, SharhBookScreen(content: content, db: commentary, edition: e));
      expect(find.text(frontMatter), findsOneWidget);
      expect(find.text('vol. 1'), findsOneWidget, reason: 'a page the print does not number');
      expect(find.text('Book 2 \u00B7 vol. 1, p. 12'), findsOneWidget);
      expect(font(tester, '\u061F'), allOf(isNotNull, isNot('Hafs')), reason: 'Hafs has no question mark');

      await tap(tester, 'sharh_front');
      expect(find.text('FOREWORD \u0662 WORDS', findRichText: true), findsOneWidget);
      expect(font(tester, '\u0662'), allOf(isNotNull, isNot('Hafs')), reason: 'Hafs draws a digit as an ayah ornament');
      expect(font(tester, ' WORDS'), 'Hafs');
      await tap(tester, 'sharh_vol:1');
      expect(find.byType(CommentaryScreen), findsOneWidget);
      expect(find.textContaining('None', findRichText: true), findsNothing);
      await tester.pageBack();
      await settle(tester);
      await tap(tester, 'close');

      await tap(tester, 'sharh_book_1');
      expect(find.text('No. 1 \u00B7 vol. 1, p. 9'), findsOneWidget);
      expect(find.text('F ONE F TWO', findRichText: true), findsOneWidget, reason: 'no markers in the list');
      await tap(tester, 'sharh_1');
      expect(find.byType(CommentaryScreen), findsOneWidget);
    });
  });

  test('the Arabic titles are Arabic', () {
    for (final t in bookTitlesAr.values) {
      expect(RegExp('^[\u0621-\u064A ]+\$').hasMatch(t), isTrue);
    }
  });
}
