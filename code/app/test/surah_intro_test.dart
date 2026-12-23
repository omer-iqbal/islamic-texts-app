import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:mushaf_study/src/content.dart';
import 'package:mushaf_study/src/contextual/contextual_screen.dart';
import 'package:mushaf_study/src/contextual/divisions.dart';
import 'package:mushaf_study/src/mushaf.dart';
import 'package:mushaf_study/src/mushaf_choice/edition.dart';
import 'package:mushaf_study/src/settings.dart';
import 'package:mushaf_study/src/surah_intro.dart';
import 'package:mushaf_study/src/surah_list.dart';
import 'package:mushaf_study/src/tafsir.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:sqflite_common_ffi/sqflite_ffi.dart';

import 'contextual_test.dart' as cx;
import 'mushaf_choice_test.dart' as base;
import 'notes_test.dart' as notes;
import 'tafsir_test.dart' as tafsir_fixture;

/// The database is read for real (sqflite_ffi): let it answer, then draw.
Future<void> settle(WidgetTester tester) async {
  for (var i = 0; i < 3; i++) {
    await tester.runAsync(() => Future<void>.delayed(const Duration(milliseconds: 50)));
    await tester.pumpAndSettle();
  }
}

Widget app(Settings settings, Widget home) => SettingsScope(
  settings: settings,
  child: MaterialApp(
    theme: themeFor(Palette.light, Brightness.light),
    builder: (context, child) => Directionality(textDirection: TextDirection.rtl, child: child!),
    home: home,
  ),
);

void main() {
  group('introStart', () {
    test('whole paragraphs, enough for the lines shown', () {
      final (shown, cut) = introStart('ONE\n\nTWO');
      expect(shown, ['ONE', 'TWO']);
      expect(cut, isFalse);
      final p = 'W' * 1000;
      final (long, cut2) = introStart('$p\n$p\n$p\n$p');
      expect(long, [p, p, p]);
      expect(cut2, isTrue);
      final (alone, _) = introStart('W' * (introLaidOut + 1));
      expect(alone, hasLength(1), reason: 'the first paragraph always');
    });
  });

  group('surah page', () {
    late Database db, tafsir;
    late Settings settings;
    late Content content;

    setUp(() async {
      SharedPreferences.setMockInitialValues({});
      settings = await Settings.load();
      db = await notes.makeDb();
      tafsir = await tafsir_fixture.tafsirDb();
      content = await Content.forTest(db, await SharedPreferences.getInstance(), base.surahs, tafsir: tafsir);
    });
    tearDown(() async {
      await tafsir.close();
      await db.close();
    });

    RichText introText(WidgetTester tester, String id) => tester.widget<RichText>(
      find.descendant(of: find.byKey(ValueKey('surah_intro_text_$id')), matching: find.byType(RichText)),
    );

    Future<void> pumpIntro(WidgetTester tester, int surah) async {
      tester.view.physicalSize = const Size(500, 1600);
      tester.view.devicePixelRatio = 1;
      addTearDown(tester.view.reset);
      await tester.pumpWidget(app(settings, SurahIntroScreen(content: content, surah: surah)));
      await settle(tester);
    }

    testWidgets("the surah's details, and each work's introduction; a tap opens it, then the first ayah's comment", (
      tester,
    ) async {
      await pumpIntro(tester, 1);
      expect(find.text('First'), findsOneWidget, reason: 'the title');
      expect(find.text('The first'), findsOneWidget);
      expect(find.text('Surah 1'), findsOneWidget);
      for (final word in ['Meccan', 'Medinan', 'ayahs', 'page']) {
        expect(find.textContaining(word), findsNothing, reason: 'disputed, and no source cited');
      }
      expect(find.byKey(const ValueKey('surah_intro_a')), findsOneWidget);
      expect(find.byKey(const ValueKey('surah_intro_b')), findsNothing, reason: 'work B has no introduction');
      expect(find.text('Author A \u00B7 Work A'), findsOneWidget);
      expect(find.textContaining('A INTRO', findRichText: true), findsOneWidget);
      expect(find.byKey(const ValueKey('surah_intro_more_a')), findsNothing, reason: 'shown whole');

      await tester.tap(find.byKey(const ValueKey('surah_intro_a')));
      await settle(tester);
      expect(find.byType(TafsirScreen), findsOneWidget);
      expect(find.text('Surah 1, introduction \u00B7 vol. 1, p. 1'), findsOneWidget);
      await tester.tap(find.byKey(const ValueKey('tafsir_after')));
      await settle(tester);
      expect(find.textContaining('A FIRST', findRichText: true), findsOneWidget);
    });

    testWidgets('a long introduction shows its opening and "Read on"', (tester) async {
      final p = 'LONG ${'W' * 300}';
      await tester.runAsync(
        () => tafsir.insert('tafsir_passage', {
          'edition_id': 'b',
          'place': '2:intro',
          'seq': 3,
          'surah': 2,
          'first_ayah': 0,
          'last_ayah': 0,
          'first_page': '2:12',
          'last_page': '2:12',
          'text': '$p\n$p\nTHIRD',
          'kind': 'surah_intro',
        }),
      );
      await pumpIntro(tester, 2);
      expect(find.text('Surah 2'), findsOneWidget);
      expect(find.byKey(const ValueKey('surah_intro_more_b')), findsOneWidget);
      expect(introText(tester, 'b').maxLines, introLines);
    });

    testWidgets('every opening is shown the same way: a heading and a long paragraph, 12 lines, "Read on"', (
      tester,
    ) async {
      // The phone check (2026-12-23): al-Qurtubi's preview showed only his heading, "[tafsir surat al-Rahman]".
      final p = 'word ' * 400;
      await tester.runAsync(
        () => tafsir.insert('tafsir_passage', {
          'edition_id': 'b',
          'place': '2:intro',
          'seq': 3,
          'surah': 2,
          'first_ayah': 0,
          'last_ayah': 0,
          'first_page': '2:12',
          'last_page': '2:12',
          'text': '[HEADING]\n$p',
          'kind': 'surah_intro',
        }),
      );
      await pumpIntro(tester, 2);
      final text = introText(tester, 'b');
      expect(text.text.toPlainText(), contains('word word'), reason: 'the paragraph after the heading');
      expect(text.maxLines, introLines);
      expect(find.byKey(const ValueKey('surah_intro_more_b')), findsOneWidget);
    });

    testWidgets('the surah list: no Meccan or Medinan, ayah count or start page', (tester) async {
      await tester.pumpWidget(app(settings, SurahListScreen(content: content)));
      await settle(tester);
      expect(find.byKey(const ValueKey('surah_1')), findsOneWidget);
      expect(find.textContaining('The first'), findsOneWidget, reason: 'the names stay');
      for (final word in ['Meccan', 'Medinan', 'ayahs', 'p. ']) {
        expect(find.textContaining(word), findsNothing, reason: 'disputed, and no source cited');
      }
    });

    testWidgets('a surah no work introduces says so', (tester) async {
      await pumpIntro(tester, 2);
      expect(find.byKey(const ValueKey('surah_intro_none')), findsOneWidget);
    });
  });

  group('opened from the surah name', () {
    testWidgets("the page view: the band where a surah starts, and the title's name", (tester) async {
      SharedPreferences.setMockInitialValues({});
      final settings = await Settings.load()
        ..mushaf = MushafEdition.indopak;
      late Database db;
      late Content content;
      await tester.runAsync(() async {
        db = await base.makeDb();
        content = await Content.forTest(db, await SharedPreferences.getInstance(), base.surahs);
        await content.page(2);
      });
      addTearDown(() => tester.runAsync(db.close));
      await tester.pumpWidget(await base.app(settings, MushafScreen(content: content, page: 2)));
      await tester.pump();

      await tester.tap(find.byKey(const ValueKey('surah_band_2')));
      await settle(tester);
      expect(tester.widget<SurahIntroScreen>(find.byType(SurahIntroScreen)).surah, 2);
      expect(find.text('Second'), findsOneWidget);
      expect(find.byKey(const ValueKey('surah_intro_none')), findsOneWidget, reason: 'no tafsir in this build');

      await tester.pageBack();
      await settle(tester);
      expect(find.byType(SurahIntroScreen), findsNothing);
      await tester.tap(find.byKey(const ValueKey('surah_title_2')));
      await settle(tester);
      expect(tester.widget<SurahIntroScreen>(find.byType(SurahIntroScreen)).surah, 2);
    });

    testWidgets("the ruku view: the name over a surah's first ayah, and the title", (tester) async {
      SharedPreferences.setMockInitialValues({});
      final settings = await Settings.load();
      late Database db;
      late Content content;
      await tester.runAsync(() async {
        db = await cx.makeDb();
        // What Content reads that this fixture leaves out: the surah table and the basmala's glyphs.
        await db.execute('CREATE TABLE surah (surah_no INTEGER PRIMARY KEY)');
        await db.execute('INSERT INTO surah VALUES (1), (2)');
        await db.execute("UPDATE mushaf_word SET glyph = 'g' || word_id WHERE glyph IS NULL");
        content = await Content.forTest(db, await SharedPreferences.getInstance(), cx.surahs);
      });
      addTearDown(() => tester.runAsync(db.close));
      tester.view.physicalSize = const Size(500, 1600);
      tester.view.devicePixelRatio = 1;
      addTearDown(tester.view.reset);
      await tester.pumpWidget(
        app(
          settings,
          Builder(
            builder: (context) => TextButton(
              onPressed: () => openContextual(context, content, 'none:1'), // the first division, first unit
              child: const Text('open'),
            ),
          ),
        ),
      );
      await tester.tap(find.text('open'));
      await settle(tester);
      expect(find.byType(ContextualScreen), findsOneWidget);

      await tester.tap(find.byKey(const ValueKey('cx_surah_1')));
      await settle(tester);
      expect(tester.widget<SurahIntroScreen>(find.byType(SurahIntroScreen)).surah, 1);
      expect(find.text('First'), findsOneWidget);

      await tester.pageBack();
      await settle(tester);
      await tester.tap(find.byKey(const ValueKey('cx_title_surah_1')));
      await settle(tester);
      expect(tester.widget<SurahIntroScreen>(find.byType(SurahIntroScreen)).surah, 1);
    });

    testWidgets('without a way to open it, the name is no button', (tester) async {
      SharedPreferences.setMockInitialValues({});
      final settings = await Settings.load();
      late Database db;
      await tester.runAsync(() async => db = await cx.makeDb());
      addTearDown(() => tester.runAsync(db.close));
      final source = SqlContextSource(db, cx.surahs);
      final division = (await tester.runAsync(source.divisions))!.first;
      await tester.pumpWidget(
        app(
          settings,
          ContextualScreen(source: source, division: division, unit: 1, openVerse: (context, s, a, d) async => null),
        ),
      );
      await settle(tester);
      expect(find.byKey(const ValueKey('cx_surah_1')), findsNothing);
      expect(find.byKey(const ValueKey('cx_title_surah_1')), findsNothing);
      expect(find.byKey(const ValueKey('cx_title')), findsOneWidget);
    });
  });
}
