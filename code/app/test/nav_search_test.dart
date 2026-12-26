/// The bar at the foot of every page (nav_bar.dart) and the search it opens (search/). Texts are made up.
library;

import 'dart:io';

import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:mushaf_study/src/content.dart';
import 'package:mushaf_study/src/hadith.dart';
import 'package:mushaf_study/src/home.dart';
import 'package:mushaf_study/src/keyboard_gap.dart';
import 'package:mushaf_study/src/mushaf.dart';
import 'package:mushaf_study/src/nav_bar.dart';
import 'package:mushaf_study/src/search.dart';
import 'package:mushaf_study/src/search/places.dart';
import 'package:mushaf_study/src/settings.dart';
import 'package:path/path.dart' as p;
import 'package:shared_preferences/shared_preferences.dart';
import 'package:sqflite_common_ffi/sqflite_ffi.dart';

import 'hadith_screen_test.dart' as hadiths;
import 'mushaf_choice_test.dart' as base;
import 'notes_test.dart' as notes;

const bukhari = HadithCollection('bukhari', '\u0627\u0644\u0628\u062E\u0627\u0631\u064A', 'Sahih al-Bukhari');
const muslim = HadithCollection('muslim', '\u0645\u0633\u0644\u0645', 'Sahih Muslim');
const malik = HadithCollection('malik', '\u0645\u0627\u0644\u0643', 'Muwatta Malik');

/// Bukhari 1 and 2; two chains of Muslim 1 (and another hadith whose number in its book is 1); Muslim 9, which
/// its copy numbers 1009; Malik's 1 in each of four books.
Future<Database> makeHadith(String path) async {
  final h = await hadiths.makeHadithDb(path);
  await h.delete('hadith');
  await h.delete('hadith_ref');
  await h.delete('hadith_text');
  await h.execute('CREATE TABLE hadith_book (collection TEXT, book_no INT, number TEXT, title_ar TEXT, title_en TEXT)');
  Future<void> add(String collection, String key, int seq, int book, List<(String, String)> refs) async {
    await h.insert('hadith', {'key': key, 'collection': collection, 'seq': seq, 'book_no': book, 'chapter_no': 1});
    for (final (scheme, value) in refs) {
      await h.insert('hadith_ref', {'hadith_key': key, 'scheme': scheme, 'value': value});
    }
    await h.insert('hadith_text', {'hadith_key': key, 'words': 'WORD$seq\t\t\tm\t\t\nNEXT\t\t.\tm\t\t'});
  }

  await add('bukhari', 'bukhari:1', 1, 1, [('print_number', '1')]);
  await add('bukhari', 'bukhari:2', 2, 1, [('print_number', '2')]);
  await add('muslim', 'muslim:1', 1, 1, [('abd_al_baqi', '1'), ('print_number', '5')]);
  await add('muslim', 'muslim:2', 2, 1, [('abd_al_baqi', '1'), ('print_number', '6')]);
  await add('muslim', 'muslim:3', 3, 2, [('abd_al_baqi', '9'), ('abd_al_baqi_copy', '1009'), ('print_number', '1')]);
  for (var b = 1; b <= 4; b++) {
    await add('malik', 'malik:$b', b, b, [('print_number', '1')]);
    await h.insert('hadith_book', {'collection': 'malik', 'book_no': b, 'title_ar': '', 'title_en': 'Book $b'});
  }
  return h;
}

void main() {
  late Directory dir;
  late Database db, hadith;
  late Settings settings;
  late Content content;

  setUp(() async {
    SharedPreferences.setMockInitialValues({});
    settings = await Settings.load();
    dir = await Directory.systemTemp.createTemp('nav_search_test');
    db = await notes.makeDb();
    hadith = await makeHadith(p.join(dir.path, 'hadith.sqlite'));
    content = await Content.forTest(
      db,
      await SharedPreferences.getInstance(),
      base.surahs,
      hadith: hadith,
      collections: const [malik, bukhari, muslim],
    );
  });
  tearDown(() async {
    await hadith.close();
    await db.close();
    await dir.delete(recursive: true);
  });

  group('what is typed', () {
    String wanted(String raw) => switch (Wanted.parse(raw, base.surahs, const [malik, bukhari, muslim])) {
      WantedQuran(query: VerseQuery(:final surah, :final ayah)) => 'verse $surah:$ayah',
      WantedQuran(query: PageQuery(:final page)) => 'page $page',
      WantedQuran(query: SurahQuery(:final surah)) => 'surah $surah',
      WantedQuran() => '?',
      WantedNumber(:final number) => 'number $number',
      WantedHadith(:final collections, :final number) => '${[for (final c in collections) c.id].join('+')} $number',
      WantedVerses(:final verses) => 'verses ${[for (final v in verses) '${v.surah}:${v.ayah}'].join(' ')}',
      WantedName(:final text) => 'name $text',
    };

    test('verses, pages, numbers, a hadith by its collection, a verse by its surah, names', () {
      final name = base.surahs.first.nameLatin;
      expect(
        {
          for (final s in ['2:1', '\u0662:\u0661', '2:', 'p 50', '6', '\u0666', '7000', 'surah 2']) s: wanted(s),
        },
        {
          '2:1': 'verse 2:1',
          '\u0662:\u0661': 'verse 2:1',
          '2:': 'surah 2',
          'p 50': 'page 50',
          '6': 'number 6',
          '\u0666': 'number 6',
          '7000': 'number 7000',
          'surah 2': 'surah 2',
        },
      );
      expect(wanted('bukhari 6'), 'bukhari 6');
      expect(wanted('Al-Bukhari: 6'), 'bukhari 6');
      expect(wanted('\u0627\u0644\u0628\u062E\u0627\u0631\u064A \u0666'), 'bukhari 6');
      expect(wanted('hadith 6'), 'malik+bukhari+muslim 6');
      expect(wanted('$name 1'), 'verses 1:1');
      expect(wanted('muslim'), 'name muslim');
    });
  });

  group('what is found', () {
    Future<List<Place>> find(String raw) => PlaceFinder(content, settings).find(raw).last;

    test('a number: the surah, the page, then the hadith with the number their collection is cited by', () async {
      final found = await find('1');
      expect(
        [for (final f in found) f.key],
        [
          'surah_1',
          'page_1',
          'hadith_bukhari:1',
          'hadith_muslim:1', // once, at its first chain; not Muslim 9, whose number in its book is 1
          'hadith_malik:1', // four books each have a 1: after the others
          'hadith_malik:2',
          'hadith_malik:3',
          'hadith_malik:4',
        ],
      );
      expect((found[2].title, found[2].arabic), ('Sahih al-Bukhari 1', 'WORD1 NEXT.'));
      expect(found[3].english, 'He said');
      expect((found[4].title, found[4].detail), ('Muwatta Malik 1', 'Book 1'));
    });

    test('the surah and the page come before the hadith are read', () async {
      expect([for (final f in await PlaceFinder(content, settings).find('1').first) f.key], ['surah_1', 'page_1']);
    });

    test('a number its copy has wrong finds the hadith, under its right number', () async {
      final found = await find('muslim 1009');
      expect([for (final f in found) (f.key, f.title)], [('hadith_muslim:3', 'Sahih Muslim 9 (its copy has 1009)')]);
    });

    test('a verse: its Arabic and its translation, without note numbers', () async {
      settings.verseTranslations = ['en.a1'];
      final found = await find('1:1');
      expect(found.single.key, 'verse_1:1');
      expect(found.single.arabic, isNotEmpty);
      expect(found.single.english, isNotEmpty);
      expect(found.single.english, isNot(contains('[^')));
      expect(await find('1:99'), isEmpty);
      expect(await find('99:1'), isEmpty);
    });

    test('a name: surahs, then books', () async {
      expect([for (final f in await find('bukhari')) f.key], ['home_bukhari']);
      expect([for (final f in await find(base.surahs.first.nameLatin)) f.key], contains('surah_1'));
      expect(await find('zzzz'), isEmpty);
    });

    // The real databases, if app_bundle.py has built them: the list must fill as fast as one types.
    const asset = 'assets/hadith.sqlite';
    test('real data: hadith 6 of every collection, within a third of a second', () async {
      final real = await databaseFactoryFfiNoIsolate.openDatabase(
        File(asset).absolute.path,
        options: OpenDatabaseOptions(readOnly: true),
      );
      addTearDown(real.close);
      final c = await Content.forTest(
        db,
        await SharedPreferences.getInstance(),
        base.surahs,
        hadith: real,
        collections: const [malik, bukhari, muslim],
      );
      final sw = Stopwatch()..start();
      final found = await PlaceFinder(c, settings).find('hadith 6').last;
      expect(sw.elapsedMilliseconds, lessThan(330));
      expect([for (final f in found.take(2)) f.key], ['hadith_bukhari:6', 'hadith_muslim:6']);
      expect(found.skip(2).every((f) => f.key.startsWith('hadith_malik:') && f.detail.isNotEmpty), isTrue);
      expect(found.every((f) => f.arabic.isNotEmpty), isTrue);
    }, skip: File(asset).existsSync() ? null : 'run app_bundle.py first: $asset is missing');
  });

  group('the bar', () {
    final navigator = GlobalKey<NavigatorState>();

    Future<void> settle(WidgetTester tester) async {
      for (var i = 0; i < 4; i++) {
        await tester.runAsync(() => Future<void>.delayed(const Duration(milliseconds: 30)));
        await tester.pump();
        await tester.pump(const Duration(milliseconds: 400));
      }
    }

    Future<void> pump(WidgetTester tester) async {
      tester.view.physicalSize = const Size(500, 1000);
      tester.view.devicePixelRatio = 1;
      addTearDown(tester.view.reset);
      final routes = TopRoute();
      final shown = ValueNotifier<Content?>(content);
      await tester.pumpWidget(
        MaterialApp(
          navigatorKey: navigator,
          navigatorObservers: [routes],
          theme: themeFor(Palette.blue, Brightness.dark),
          builder: (context, child) => SettingsScope(
            settings: settings,
            child: Directionality(
              textDirection: TextDirection.rtl,
              child: WithNavBar(navigator: navigator, routes: routes, content: shown, child: child!),
            ),
          ),
          home: HomeScreen(content: content),
        ),
      );
      await settle(tester);
    }

    Finder key(String k) => find.byKey(ValueKey(k));
    Future<void> tap(WidgetTester tester, String k) async {
      await tester.tap(key(k));
      await settle(tester);
    }

    testWidgets('Home closes every page; Settings opens once however often it is pressed', (tester) async {
      await pump(tester);
      await tap(tester, 'home_quran');
      await tap(tester, 'nav_settings');
      await tap(tester, 'nav_settings');
      expect(key('settings_list'), findsOneWidget);
      await tap(tester, 'close');
      expect(key('surah_list'), findsOneWidget, reason: 'one Settings page was open, not two');
      await tap(tester, 'nav_settings');
      await tap(tester, 'nav_home');
      expect(key('home'), findsOneWidget);
      expect(navigator.currentState!.canPop(), isFalse);
    });

    testWidgets('Home asks a page that asks before it closes', (tester) async {
      await pump(tester);
      var asked = 0;
      navigator.currentState!.push(
        MaterialPageRoute<void>(
          builder: (_) => PopScope(
            canPop: false,
            onPopInvokedWithResult: (_, _) => asked++,
            child: const Scaffold(body: Text('typing')),
          ),
        ),
      );
      await settle(tester);
      await tap(tester, 'nav_home');
      expect(asked, 1);
      expect(find.text('typing'), findsOneWidget);
    });

    testWidgets('the bar gives way to the keyboard, and the page has its whole height again after', (tester) async {
      await pump(tester);
      final before = tester.getSize(key('home')).height;
      tester.view.viewInsets = const FakeViewPadding(bottom: 300);
      await settle(tester);
      expect(key('nav_bar'), findsNothing);
      tester.view.viewInsets = FakeViewPadding.zero;
      await settle(tester);
      expect(key('nav_bar'), findsOneWidget);
      expect(tester.getSize(key('home')).height, before);
    });

    testWidgets('room still kept for a keyboard that has gone is asked for again, but not while typing', (
      tester,
    ) async {
      final asked = <String>[];
      tester.binding.defaultBinaryMessenger.setMockMethodCallHandler(KeyboardGapGuard.channel, (call) async {
        asked.add(call.method);
        if (asked.length == 2) tester.view.viewInsets = FakeViewPadding.zero; // what Android answers with
        return null;
      });
      addTearDown(() => tester.binding.defaultBinaryMessenger.setMockMethodCallHandler(KeyboardGapGuard.channel, null));
      await pump(tester);
      final before = tester.getSize(key('home')).height;
      await tap(tester, 'home_quran');
      await tester.tap(key('search'));
      tester.view.viewInsets = const FakeViewPadding(bottom: 300);
      await settle(tester);
      await tester.pump(const Duration(seconds: 3));
      expect(asked, isEmpty, reason: 'the keyboard is in use');

      await tap(tester, 'close'); // the page changes, the keyboard goes, its room is still kept
      await tester.pump(const Duration(seconds: 5));
      await settle(tester);
      expect(asked, ['refreshInsets', 'refreshInsets'], reason: 'until the room is free');
      expect(tester.getSize(key('home')).height, before);
    });

    testWidgets('every page has its title in the one size of the bars', (tester) async {
      double size(String title) => tester
          .widget<RichText>(
            find.descendant(
              of: find.descendant(of: find.byType(AppBar), matching: find.text(title)),
              matching: find.byType(RichText),
            ),
          )
          .text
          .style!
          .fontSize!;
      await pump(tester);
      expect(size('Library'), 16);
      await tap(tester, 'home_quran');
      expect(size('Quran'), 16);
      await tap(tester, 'nav_settings');
      expect(size('Settings'), 16);
    });

    testWidgets('the search lists as one types; a tap goes there, and back returns to where it was opened', (
      tester,
    ) async {
      await pump(tester);
      await tap(tester, 'home_quran');
      await tap(tester, 'nav_search');
      expect(find.text('a verse'), findsOneWidget, reason: 'nothing typed: what can be');
      await tester.enterText(key('jump_search'), '2');
      await settle(tester);
      expect(key('jump_surah_2'), findsOneWidget);
      expect(key('jump_hadith_bukhari:2'), findsOneWidget);
      await tap(tester, 'jump_hadith_bukhari:2');
      expect(tester.widget<HadithScreen>(find.byType(HadithScreen)).index, 1);
      await tap(tester, 'close');
      expect(key('surah_list'), findsOneWidget);

      await tap(tester, 'nav_search');
      expect(tester.widget<TextField>(key('jump_search')).controller!.text, '2', reason: 'the last search is kept');
      expect(key('jump_surah_2'), findsOneWidget);
      await tester.enterText(key('jump_search'), '1:1');
      await tester.testTextInput.receiveAction(TextInputAction.go); // before the answer is there
      await settle(tester);
      expect(tester.widget<MushafScreen>(find.byType(MushafScreen)).ayah, '1:1');
    });

    testWidgets('a tap at the top of the first result opens it: it is clear of the cursor over it', (tester) async {
      await pump(tester);
      await tap(tester, 'nav_search');
      await tester.enterText(key('jump_search'), '2');
      await settle(tester);
      // On the phone the field keeps a cursor's handle under the cursor, where a tap opens its own menu.
      await tester.tap(key('jump_search'));
      await settle(tester);
      final field = tester.state<EditableTextState>(find.byType(EditableText)).renderEditable;
      final caret = field.localToGlobal(field.getLocalRectForCaret(const TextPosition(offset: 1)).bottomCenter);
      final first = tester.getTopLeft(key('jump_surah_2')).dy;
      await tester.tapAt(Offset(caret.dx, first + 2));
      await settle(tester);
      expect(key('jump_search'), findsNothing);
    });
  });

  test('every theme sets its bars apart from its paper, and its text can be read on both', () {
    double contrast(Color a, Color b) {
      final x = a.computeLuminance() + 0.05, y = b.computeLuminance() + 0.05;
      return x > y ? x / y : y / x;
    }

    for (final p in [Palette.light, Palette.dark, Palette.blue]) {
      expect(p.bar, isNot(p.paper));
      for (final ground in [p.paper, p.bar]) {
        expect(contrast(p.ink, ground), greaterThan(7));
        expect(contrast(p.accent, ground), greaterThan(4.5));
      }
      expect(themeFor(p, Brightness.dark).appBarTheme.backgroundColor, p.bar);
    }
  });
}
