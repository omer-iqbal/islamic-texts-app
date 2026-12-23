import 'dart:convert';

import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:mushaf_study/src/content.dart';
import 'package:mushaf_study/src/qul_text.dart';
import 'package:mushaf_study/src/settings.dart';
import 'package:mushaf_study/src/urdu.dart';
import 'package:mushaf_study/src/verse.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:sqflite_common_ffi/sqflite_ffi.dart';

import 'mushaf_choice_test.dart' as base;
import 'notes_test.dart' as notes;
import 'tafsir_test.dart' as t;

/// tafsir_test's made-up works, with two QUL works added: English 'en' (died 1442) and Urdu 'ur'
/// (died 1443), each one group of 1:1-2 that runs on into surah 2 (2:1 is 'continued').
Future<Database> qulDb() async {
  final db = await t.tafsirDb();
  for (final (id, lang, died, text) in [
    ('en', 'en', '1442 AH', '<p lang="en">EN ONE &amp; <quran ref="/2/1-1">QUOTED</quran>.</p><p>EN TWO</p>'),
    ('ur', 'ur', '1443 AH', '<p lang="ur">UR ONE</p>'),
  ]) {
    await db.insert('tafsir_edition', {
      'edition_id': id,
      'work': id,
      'title': 'Work ${id.toUpperCase()}',
      'author': 'Author ${id.toUpperCase()}',
      'print': 'as QUL gives it',
      'source': 'qul',
      'shamela_id': '',
      'ayahs_by': 'qul_groups',
      'left_out': '',
      'about': jsonEncode({
        'language': lang,
        'work': {'title': 'Work ${id.toUpperCase()}', 'author': 'Author ${id.toUpperCase()}', 'author_died': died},
        'about': ['QUL ABOUT.'],
      }),
    });
    await db.insert('tafsir_passage', {
      'edition_id': id,
      'place': '1:1-2',
      'seq': 1,
      'surah': 1,
      'first_ayah': 1,
      'last_ayah': 2,
      'first_page': null,
      'last_page': null,
      'text': text,
      'kind': 'ayahs',
    });
    for (final (s, a, how) in [(1, 1, 'passage'), (1, 2, 'passage'), (2, 1, 'continued')]) {
      await db.insert('tafsir_ayah', {'edition_id': id, 'surah': s, 'ayah': a, 'place': '1:1-2', 'how': how});
    }
  }
  return db;
}

void main() {
  group('reading QUL\'s HTML', () {
    test('paragraphs, line breaks, quotations and entities; other tags hidden', () {
      expect(qulParagraphs('<p lang="en">One &amp; <b>two</b></p><p>Three<br/>four</p>'), [
        [const QulRun('One & '), const QulRun('two')],
        [const QulRun('Three'), const QulRun('\n'), const QulRun('four')],
      ]);
      expect(
        qulParagraphs(
          '<page n="24"/><note n="a"/><p>The <i>first</i> <page n="25"/>w<hyphen/>ord.   So.</p>\n<p>Two.</p>',
        ),
        [
          [
            const QulRun('The '),
            const QulRun('first', italic: true),
            const QulRun(' '),
            const QulRun('w'),
            const QulRun('ord. So.'),
          ],
          [const QulRun('Two.')],
        ],
      );
      expect(qulParagraphs('<p>See <quran ref="/2/255-257">it</quran>, and <quran ref="/3/7">this</quran>.</p>'), [
        [
          const QulRun('See '),
          const QulRun('it', surah: 2, ayah: 255, toAyah: 257),
          const QulRun(', and '),
          const QulRun('this', surah: 3, ayah: 7, toAyah: 7),
          const QulRun('.'),
        ],
      ]);
      expect(const QulRun('it', surah: 2, ayah: 255, toAyah: 257).label, '2:255\u2013257');
    });

    test('a quotation broken by a line break has one label, after its last part', () {
      final runs = qulParagraphs('<p><quran ref="/1/1">a<br>b</quran></p>').single;
      expect(
        [for (final r in runs) (r.text, r.isQuote, r.last)],
        [('a', true, false), ('\n', true, false), ('b', true, true)],
      );
    });

    test('text outside a paragraph is kept; empty paragraphs are dropped', () {
      expect(qulParagraphs('lead<p></p><p> </p><p>x</p>tail'), [
        [const QulRun('lead')],
        [const QulRun('x')],
        [const QulRun('tail')],
      ]);
    });
  });

  group('on the Verse screen', () {
    late Database db, tafsir;
    late Settings settings;
    late Content content;

    setUp(() async {
      SharedPreferences.setMockInitialValues({});
      settings = await Settings.load();
      db = await notes.makeDb();
      tafsir = await qulDb();
      content = await Content.forTest(db, await SharedPreferences.getInstance(), base.surahs, tafsir: tafsir);
    });
    tearDown(() async {
      await db.close();
      await tafsir.close();
    });

    Future<void> settle(WidgetTester tester) async {
      for (var i = 0; i < 5; i++) {
        await tester.runAsync(() => Future<void>.delayed(const Duration(milliseconds: 20)));
        await tester.pump(const Duration(milliseconds: 50));
      }
    }

    Future<void> pumpVerse(WidgetTester tester, int surah, int ayah) async {
      tester.view.physicalSize = const Size(500, 2400);
      tester.view.devicePixelRatio = 1;
      addTearDown(tester.view.reset);
      await tester.pumpWidget(
        SettingsScope(
          settings: settings,
          child: MaterialApp(
            theme: themeFor(Palette.light, Brightness.light),
            builder: (context, child) => Directionality(textDirection: TextDirection.rtl, child: child!),
            home: VerseScreen(content: content, surah: surah, ayah: ayah),
          ),
        ),
      );
      await settle(tester);
    }

    Future<void> open(WidgetTester tester, String id) async {
      final row = find.byKey(ValueKey('tafsir_${id}_1:1-2'));
      await tester.scrollUntilVisible(row, 200, scrollable: find.byType(Scrollable).first);
      await tester.tap(row);
      await settle(tester);
    }

    testWidgets('the QUL works come after the older ones; English reads left to right', (tester) async {
      await pumpVerse(tester, 1, 1);
      final rows = find.descendant(of: find.byKey(const ValueKey('tafsir')), matching: find.byType(ListTile));
      expect(
        [for (final r in tester.widgetList<ListTile>(rows)) (r.key as ValueKey).value],
        ['tafsir_b_1:1', 'tafsir_a_1:1-2', 'tafsir_en_1:1-2', 'tafsir_ur_1:1-2'],
      );
      await open(tester, 'en');
      final text = find.byKey(const ValueKey('qul_text_1:1-2'));
      expect(
        find.descendant(of: text, matching: find.textContaining('EN ONE & QUOTED', findRichText: true)),
        findsOneWidget,
      );
      expect(find.textContaining('<p', findRichText: true), findsNothing);
      final first = tester.widget<SelectableText>(find.byType(SelectableText).first);
      expect(first.textDirection, TextDirection.ltr);
    });

    testWidgets("a quotation's label opens the ayah it quotes", (tester) async {
      await pumpVerse(tester, 1, 1);
      await open(tester, 'en');
      final label = find.byKey(const ValueKey('qul_quote_0_2_1'));
      expect(find.descendant(of: label, matching: find.text('2:1')), findsOneWidget);
      await tester.tap(label);
      await settle(tester);
      final verses = tester.widgetList<VerseScreen>(find.byType(VerseScreen, skipOffstage: false)).toList();
      expect([for (final v in verses) (v.surah, v.ayah)], [(1, 1), (2, 1)]);
    });

    testWidgets('Urdu is right to left in Nastaliq', (tester) async {
      await pumpVerse(tester, 1, 1);
      await open(tester, 'ur');
      final para = tester.widget<SelectableText>(find.byType(SelectableText).first);
      expect(para.textDirection, TextDirection.rtl);
      expect(para.textSpan!.style!.fontFamily, nastaliqFamily);
    });

    testWidgets('an ayah commented on with the end of the surah before says so', (tester) async {
      await pumpVerse(tester, 2, 1);
      expect(find.text('Surah 1, ayahs 1\u20132 \u00B7 with the end of the surah before'), findsNWidgets(2));
      await open(tester, 'en');
      expect(find.byKey(const ValueKey('tafsir_continued')), findsOneWidget);
    });
  });
}
