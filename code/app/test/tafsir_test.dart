import 'dart:convert';

import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:mushaf_study/src/content.dart';
import 'package:mushaf_study/src/print_scan.dart';
import 'package:mushaf_study/src/settings.dart';
import 'package:mushaf_study/src/shamela_text.dart';
import 'package:mushaf_study/src/tafsir.dart';
import 'package:mushaf_study/src/verse.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:sqflite_common_ffi/sqflite_ffi.dart';

import 'mushaf_choice_test.dart' as base;
import 'notes_test.dart' as notes;

/// t02_tafsir_db.py's tables, with made-up works: B (died 100) and A (died 900), so the screen
/// orders them B, A; the words are English.
Future<Database> tafsirDb() async {
  final db = await databaseFactoryFfiNoIsolate.openDatabase(inMemoryDatabasePath);
  await db.execute(
    'CREATE TABLE tafsir_edition (edition_id TEXT PRIMARY KEY, work TEXT NOT NULL, title TEXT NOT NULL, '
    'author TEXT NOT NULL, print TEXT NOT NULL, source TEXT NOT NULL, shamela_id TEXT NOT NULL, '
    'ayahs_by TEXT NOT NULL, left_out TEXT NOT NULL, about TEXT NOT NULL)',
  );
  await db.execute(
    'CREATE TABLE tafsir_passage (edition_id TEXT NOT NULL, place TEXT NOT NULL, seq INTEGER NOT NULL, '
    'surah INTEGER NOT NULL, first_ayah INTEGER NOT NULL, last_ayah INTEGER NOT NULL, first_page TEXT, '
    'last_page TEXT, text TEXT NOT NULL, kind TEXT NOT NULL, PRIMARY KEY (edition_id, place))',
  );
  await db.execute(
    'CREATE TABLE tafsir_ayah (edition_id TEXT NOT NULL, surah INTEGER NOT NULL, ayah INTEGER NOT NULL, '
    'place TEXT NOT NULL, how TEXT NOT NULL, PRIMARY KEY (edition_id, surah, ayah, place))',
  );
  await db.execute(
    'CREATE TABLE tafsir_margin (edition_id TEXT NOT NULL, place TEXT NOT NULL, volume TEXT NOT NULL, '
    'page INTEGER NOT NULL, text TEXT NOT NULL, PRIMARY KEY (edition_id, place))',
  );
  for (final (id, title, author, died) in [
    ('a', 'Work A', 'Author A', '900 AH'),
    ('b', 'Work B', 'Author B', '100 AH'),
  ]) {
    await db.insert('tafsir_edition', {
      'edition_id': id,
      'work': id,
      'title': title,
      'author': author,
      'print': 'Print of $title',
      'source': 's',
      'shamela_id': '1',
      'ayahs_by': 'anchor',
      'left_out': '',
      'about': jsonEncode({
        'work': {'title': title, 'author': author, 'author_died': died},
        'about': ['ABOUT ONE of $title.', 'ABOUT TWO.'],
      }),
    });
  }
  Future<void> passage(String id, String place, int seq, int s, int a1, int a2, String p1, String p2, String text) =>
      db.insert('tafsir_passage', {
        'edition_id': id,
        'place': place,
        'seq': seq,
        'surah': s,
        'first_ayah': a1,
        'last_ayah': a2,
        'first_page': p1,
        'last_page': p2,
        'text': text,
        'kind': a1 == 0 ? 'surah_intro' : 'ayahs',
      });
  await passage('a', '1:intro', 1, 1, 0, 0, '1:1', '1:1', 'A INTRO');
  await passage(
    'a',
    '1:1-2',
    2,
    1,
    1,
    2,
    '1:2',
    '1:4',
    'A FIRST\n\n<page n="1:3"/>A SECOND (\u00AC1)\n<page n="1:4"/>A THIRD',
  );
  await passage('a', '2:1', 3, 2, 1, 1, '1:5', '1:5', 'A FOURTH');
  await passage('b', '1:1', 1, 1, 1, 1, '2:10', '2:10', 'B ONE');
  await passage('b', '1:2', 2, 1, 2, 2, '2:11', '2:11', 'B TWO');
  for (final (id, s, a, place, how) in [
    ('a', 1, 1, '1:1-2', 'passage'),
    ('a', 1, 2, '1:1-2', 'passage'),
    ('a', 2, 1, '2:1', 'passage'),
    ('b', 1, 1, '1:1', 'passage'),
    ('b', 1, 2, '1:1', 'passage'),
    ('b', 1, 2, '1:2', 'passage'),
    ('b', 2, 1, '1:2', 'nearby'),
  ]) {
    await db.insert('tafsir_ayah', {'edition_id': id, 'surah': s, 'ayah': a, 'place': place, 'how': how});
  }
  await db.insert('tafsir_margin', {
    'edition_id': 'a',
    'place': 'margin:1:3',
    'volume': '1',
    'page': 3,
    'text': 'MARGIN',
  });
  return db;
}

/// The quotations table (t02_tafsir_db.py): in passage a 1:1-2, "SECOND" quotes 2:1, and in passage
/// b 1:1, "ONE" quotes 1:2.
Future<void> addQuotes(Database db) async {
  await db.execute(
    'CREATE TABLE tafsir_quote (edition_id TEXT NOT NULL, place TEXT NOT NULL, start_at INTEGER NOT NULL, '
    'end_at INTEGER NOT NULL, mark TEXT NOT NULL, surah INTEGER NOT NULL, ayah INTEGER NOT NULL, '
    'word INTEGER NOT NULL, to_surah INTEGER NOT NULL, to_ayah INTEGER NOT NULL, to_word INTEGER NOT NULL, '
    'how TEXT NOT NULL, PRIMARY KEY (edition_id, place, start_at))',
  );
  for (final (id, place, word, s, a) in [('a', '1:1-2', 'SECOND', 2, 1), ('b', '1:1', 'ONE', 1, 2)]) {
    final text =
        (await db.rawQuery('SELECT text FROM tafsir_passage WHERE edition_id = ? AND place = ?', [
              id,
              place,
            ])).first['text']
            as String;
    final at = text.indexOf(word);
    await db.insert('tafsir_quote', {
      'edition_id': id,
      'place': place,
      'start_at': at,
      'end_at': at + word.length,
      'mark': 'plain',
      'surah': s,
      'ayah': a,
      'word': 1,
      'to_surah': s,
      'to_ayah': a,
      'to_word': 1,
      'how': 'surah',
    });
  }
}

String plain(InlineSpan s) => s.toPlainText(includePlaceholders: false);

void main() {
  late Database db, tafsir;
  late Settings settings;
  late Content content;

  setUp(() async {
    SharedPreferences.setMockInitialValues({});
    settings = await Settings.load();
    db = await notes.makeDb();
    tafsir = await tafsirDb();
    content = await Content.forTest(db, await SharedPreferences.getInstance(), base.surahs, tafsir: tafsir);
  });
  tearDown(() async {
    await db.close();
    await tafsir.close();
  });

  group('data', () {
    test('the works by the death of their authors; each ayah its passages, the nearest one marked', () async {
      expect(
        [for (final e in await tafsirEditions(tafsir)) (e.id, e.author, e.about.length)],
        [('b', 'Author B', 2), ('a', 'Author A', 2)],
      );
      final one = await tafsirFor(tafsir, 1, 2);
      expect(
        [for (final p in one['a']!) (p.place, p.ayahs, p.pages)],
        [('1:1-2', 'Surah 1, ayahs 1\u20132', 'vol. 1, pp. 2\u20134')],
      );
      expect([for (final p in one['b']!) p.place], ['1:1', '1:2'], reason: 'an ayah in two passages');
      final near = (await tafsirFor(tafsir, 2, 1))['b']!.single;
      expect((near.place, near.nearby), ('1:2', true));
      expect((await tafsirFor(tafsir, 2, 1))['a']!.single.nearby, isFalse);
    });

    test("two editions of one work are told apart by language; QUL's text is named as QUL's", () async {
      for (final (id, title, language, source) in [
        ('a', 'Work', 'ur', 'print-pdf'),
        ('b', 'Work', 'en', 'print-pdf'),
        ('c', 'Work C', 'en', 'qul-work-c'),
      ]) {
        final row = {
          'edition_id': id,
          'work': id,
          'title': title,
          'author': 'Au',
          'print': 'P',
          'source': source,
          'shamela_id': '',
          'ayahs_by': 'x',
          'left_out': '',
          'about': jsonEncode({'language': language}),
        };
        await db.insert('tafsir_edition', row, conflictAlgorithm: ConflictAlgorithm.replace);
      }
      expect(
        {for (final e in await tafsirEditions(db)) e.id: e.title},
        {'a': 'Work (Urdu)', 'b': 'Work (English)', 'c': 'Work C (QUL)'},
      );
    });

    test('the passage before and after; the margins of its pages', () async {
      final p = (await tafsirFor(tafsir, 1, 1))['a']!.single;
      expect((await tafsirStep(tafsir, p, -1))!.ayahs, 'Surah 1, introduction');
      expect((await tafsirStep(tafsir, p, 1))!.place, '2:1');
      expect(await tafsirStep(tafsir, (await tafsirStep(tafsir, p, 1))!, 1), isNull);
      expect(await tafsirMargins(tafsir, p), [('1:3', 'MARGIN')]);
      expect(shamelaPages(p.text, p.firstPage), ['1:2', '1:3', '1:4']);
    });

    test('the pages of a print in one volume are given without a volume', () {
      TafsirPassage p(String? a, String? b) => TafsirPassage('e', '1:1', 1, 1, 1, 1, a, b, 'TEXT', 'ayahs');
      expect(p('24', '24').pages, 'p. 24');
      expect(p('24', '26').pages, 'pp. 24\u201326');
      expect(p('1:24', '2:3').pages, 'vol. 1, p. 24 \u2013 vol. 2, p. 3');
      expect(p(null, null).pages, '');
    });

    test("a passage's quotations, in text order; none in a build without the table", () async {
      final p = (await tafsirFor(tafsir, 1, 1))['a']!.single;
      expect(await tafsirQuotes(tafsir, p), isEmpty);
      await addQuotes(tafsir);
      final q = (await tafsirQuotes(tafsir, p)).single;
      expect((p.text.substring(q.start, q.end), q.label, q.id), ('SECOND', '2:1', q.start));
    });
  });

  group('drawing the text', () {
    test('a list shows the first words: no tags, markers or line breaks, nor a tag cut in the middle', () {
      expect(shamelaOpening('<page n="1:2"/>ONE (\u00AC\u0661)\n <b>TWO</b> THREE <img src="data:'), 'ONE TWO THREE');
      expect(shamelaOpening('ONE (\u00AC'), 'ONE');
      const title = '<page n="1:2"/><span data-type="title" id=toc-1>THE HEADING</span> WORDS';
      expect(shamelaHeading(title), 'THE HEADING');
      expect(shamelaHeading('WORDS'), '');
    });

    test('a page the print does not number has no label', () {
      final s = shamelaSpan('<page n="1:None"/>ONE <page n="1:2"/>TWO', const TextStyle(), Colors.green);
      expect(plain(s), 'ONE  \u20391:2\u203A TWO');
    });

    const style = TextStyle(fontSize: 20);
    test('page markers become labels, a title a heading, other tags go; the words stay as stored', () {
      final s = shamelaSpan(
        '<span id="aya-1"></span><span data-type=\'title\' id=toc-5>HEAD</span> WORDS <page n="3:12"/>MORE',
        style,
        Colors.red,
      );
      expect(plain(s), 'HEAD WORDS  \u20393:12\u203A MORE');
      final spans = <TextSpan>[];
      s.visitChildren((c) {
        if (c is TextSpan && c.text != null) spans.add(c);
        return true;
      });
      final head = s.children!.whereType<TextSpan>().firstWhere((c) => plain(c) == 'HEAD');
      expect(head.style?.color, Colors.red);
      expect(head.style?.fontWeight, FontWeight.w600);
    });

    test("an editor's footnote marker is drawn small, or left out; the paragraphs are the lines", () {
      final s = shamelaSpan('TEXT (\u00AC12) END', style, Colors.red);
      expect(plain(s), 'TEXT  END');
      final marker = (s.children!.whereType<WidgetSpan>().single.child as Container).child as Text;
      expect((marker.data, marker.style!.fontSize, marker.style!.color), ('12', 12, Colors.red));
      final none = shamelaSpan('TEXT (\u00AC12) END', style, Colors.red, markers: false);
      expect(plain(none), 'TEXT  END');
      expect(none.children!.whereType<WidgetSpan>(), isEmpty);
      expect(shamelaParagraphs('ONE\n\n  TWO \n'), ['ONE', 'TWO']);
    });

    test("a quotation's words in the accent colour, its ayah's label after it; the words as stored", () {
      final s = shamelaSpan(
        'SAID QUOTED WORDS THEN',
        style,
        Colors.red,
        quotes: [const ShamelaQuote(5, 17, 2, 3, 2, 4)],
      );
      expect(plain(s), 'SAID QUOTED WORDS THEN');
      final coloured = [
        for (final c in s.children!.whereType<TextSpan>())
          if (c.style?.color == Colors.red) plain(c),
      ];
      expect(coloured.join(), 'QUOTED WORDS');
      final label = (s.children!.whereType<WidgetSpan>().single.child as Container).child as Text;
      expect(label.data, '2:3\u20134');
      final i = s.children!.indexWhere((c) => c is WidgetSpan);
      expect(plain(TextSpan(children: s.children!.sublist(0, i))), 'SAID QUOTED WORDS', reason: 'after its last word');
    });

    test('a quotation over two lines is cut at the line; its label comes after its last part', () {
      const text = 'AB QUOTE\n\n  GOES ON CD\nEF';
      final start = text.indexOf('QUOTE'), end = text.indexOf(' CD');
      final by = shamelaQuotesBy(text, [ShamelaQuote(start, end, 1, 1, 1, 1, id: start)]);
      expect(by.length, shamelaParagraphs(text).length);
      expect(
        [
          for (final p in by)
            for (final q in p) (q.start, q.end, q.last, q.id),
        ],
        [(3, 8, false, start), (0, 7, true, start)],
      );
      expect(by[2], isEmpty);
      expect(shamelaParagraphs(text)[1].substring(0, 7), 'GOES ON');
    });

    test('Arabic-Indic digits are drawn in the system font, not as Hafs ayah ornaments', () {
      final s = shamelaSpan('A \u0668 - B \u06F1\u06F2', style, Colors.red);
      expect(plain(s), 'A \u0668 - B \u06F1\u06F2', reason: 'the text as stored');
      final fonts = <String, String?>{};
      s.visitChildren((c) {
        if (c is TextSpan && c.text != null) fonts[c.text!] = c.style?.fontFamily;
        return true;
      });
      expect(fonts['\u0668'], isNull);
      expect(fonts['\u06F1\u06F2'], isNull);
      expect(fonts['A '], 'Hafs');
    });
  });

  group('Verse screen', () {
    // The database is read for real (sqflite_ffi): let it answer, then draw.
    Future<void> settle(WidgetTester tester) async {
      for (var i = 0; i < 3; i++) {
        await tester.runAsync(() => Future<void>.delayed(const Duration(milliseconds: 50)));
        await tester.pumpAndSettle();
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

    testWidgets('a row for each passage, the older work first; a row opens its passage', (tester) async {
      await pumpVerse(tester, 1, 2);
      final rows = find.descendant(of: find.byKey(const ValueKey('tafsir')), matching: find.byType(ListTile));
      expect(
        [for (final r in tester.widgetList<ListTile>(rows)) (r.key as ValueKey).value],
        ['tafsir_b_1:1', 'tafsir_b_1:2', 'tafsir_a_1:1-2'],
      );
      expect(find.text('Author A \u00B7 Work A'), findsOneWidget);
      expect(find.text('Surah 1, ayahs 1\u20132 \u00B7 vol. 1, pp. 2\u20134'), findsOneWidget);

      await tester.tap(find.byKey(const ValueKey('tafsir_a_1:1-2')));
      await settle(tester);
      expect(find.byType(TafsirScreen), findsOneWidget);
      expect(find.textContaining('A FIRST', findRichText: true), findsOneWidget);
      expect(find.textContaining('A SECOND', findRichText: true), findsOneWidget);
      expect(find.byKey(const ValueKey('tafsir_margins')), findsOneWidget);
      expect(find.textContaining('MARGIN', findRichText: true), findsOneWidget);
      expect(find.text('vol. 1, p. 3'), findsOneWidget);

      await tester.tap(find.byKey(const ValueKey('tafsir_after')));
      await settle(tester);
      expect(find.textContaining('A FOURTH', findRichText: true), findsOneWidget);
      expect(find.byKey(const ValueKey('tafsir_margins')), findsNothing);
      expect(find.byKey(const ValueKey('tafsir_after')), findsNothing, reason: 'the last passage');
      await tester.tap(find.byKey(const ValueKey('tafsir_before')));
      await settle(tester);
      expect(find.textContaining('A FIRST', findRichText: true), findsOneWidget);

      expect(find.text('ABOUT ONE of Work A.'), findsNothing);
      await tester.tap(find.text('About this text'));
      await settle(tester);
      expect(find.text('ABOUT ONE of Work A.'), findsOneWidget);
    });

    testWidgets('a passage links to the scan of the page it starts on, and the next passage to its own', (
      tester,
    ) async {
      await pumpVerse(tester, 1, 1);
      await tester.tap(find.byKey(const ValueKey('tafsir_a_1:1-2')));
      await settle(tester);
      expect(find.byType(PrintScanLink), findsOneWidget);
      expect(find.textContaining('Open the print'), findsNothing, reason: 'a build without the scans');
      expect(find.byKey(const ValueKey('page_1:3')), findsNothing, reason: 'a label, not a button');
      expect(find.textContaining('\u20391:3\u203A', findRichText: true), findsOneWidget);
      await tester.pageBack();
      await settle(tester);

      // t07_tafsir_scans.py's rows, shipped by app_bundle.py: page 2 is scan page 6, page 5 a reprint's page 4.
      await tester.runAsync(() async {
        await tafsir.execute(
          'CREATE TABLE print_scan (print_id TEXT, vol INTEGER, first_page INTEGER, last_page INTEGER, item TEXT, '
          'file TEXT, gap INTEGER, reprint TEXT, earlier_printing TEXT)',
        );
        await tafsir.execute("INSERT INTO print_scan VALUES ('a', 1, 1, 4, 'item', 'v1', 4, '', '')");
        await tafsir.execute("INSERT INTO print_scan VALUES ('a', 1, 5, 9, 'item', 'v1', -1, '3rd printing', '')");
      });
      expect(
        (await tester.runAsync(() => recordScan(tafsir, 'a', '1:2')))!.uri.toString(),
        'https://archive.org/details/item/v1/page/n6/mode/1up',
      );
      await tester.tap(find.byKey(const ValueKey('tafsir_a_1:1-2')));
      await settle(tester);
      expect(find.text('Open the print \u00B7 vol. 1, p. 2'), findsOneWidget);
      // Each page mark in the text opens its own page.
      final opened = <Object?>[];
      const channel = MethodChannel('mushaf_study/open');
      tester.binding.defaultBinaryMessenger.setMockMethodCallHandler(channel, (c) async {
        opened.add(c.arguments);
        return true;
      });
      addTearDown(() => tester.binding.defaultBinaryMessenger.setMockMethodCallHandler(channel, null));
      await tester.tap(find.byKey(const ValueKey('page_1:4')));
      await tester.tap(find.byKey(const ValueKey('page_1:3')));
      await settle(tester);
      expect(opened, [
        'https://archive.org/details/item/v1/page/n8/mode/1up',
        'https://archive.org/details/item/v1/page/n7/mode/1up',
      ]);

      await tester.tap(find.byKey(const ValueKey('tafsir_after')));
      await settle(tester);
      expect(find.text('Open the print \u00B7 vol. 1, p. 5 (reprint)'), findsOneWidget);
      expect(find.text('Open the print \u00B7 vol. 1, p. 2'), findsNothing);
    });

    testWidgets('the nearest passage says so', (tester) async {
      await pumpVerse(tester, 2, 1);
      expect(find.text('Surah 1, ayah 2 \u00B7 vol. 2, p. 11 \u00B7 the nearest passage'), findsOneWidget);
      await tester.tap(find.byKey(const ValueKey('tafsir_b_1:2')));
      await settle(tester);
      expect(find.textContaining('no passage for this ayah'), findsOneWidget);
    });

    testWidgets("the rows and the passage's buttons read left to right; its footnote markers are left out", (
      tester,
    ) async {
      await pumpVerse(tester, 1, 2);
      final row = find.byKey(const ValueKey('tafsir_a_1:1-2'));
      final arrow = find.descendant(of: row, matching: find.byIcon(Icons.chevron_right));
      expect(tester.getCenter(arrow).dx, greaterThan(tester.getCenter(find.text('Author A \u00B7 Work A')).dx));
      await tester.tap(row);
      await settle(tester);
      expect(find.text('1'), findsNothing, reason: 'the marker of A SECOND');
      expect(find.textContaining('A SECOND', findRichText: true), findsOneWidget);
      final before = find.byKey(const ValueKey('tafsir_before')), after = find.byKey(const ValueKey('tafsir_after'));
      expect(tester.getCenter(before).dx, lessThan(tester.getCenter(after).dx));
      expect(Directionality.of(tester.element(find.byIcon(Icons.chevron_left))), TextDirection.ltr);
    });

    testWidgets("a quotation's label opens the ayah it quotes", (tester) async {
      await addQuotes(tafsir);
      await pumpVerse(tester, 1, 1);
      await tester.tap(find.byKey(const ValueKey('tafsir_b_1:1')));
      await settle(tester);
      expect(find.byType(TafsirScreen), findsOneWidget);
      final label = find.byKey(ValueKey('quote_${'B ONE'.indexOf('ONE')}'));
      expect(find.descendant(of: label, matching: find.text('1:2')), findsOneWidget);
      await tester.tap(label);
      await settle(tester);
      final verses = tester.widgetList<VerseScreen>(find.byType(VerseScreen, skipOffstage: false)).toList();
      expect([for (final v in verses) (v.surah, v.ayah)], [(1, 1), (1, 2)]);
    });

    testWidgets('no section in a build without tafsir', (tester) async {
      content = await Content.forTest(db, await SharedPreferences.getInstance(), base.surahs);
      await pumpVerse(tester, 1, 1);
      expect(find.byKey(const ValueKey('tafsir')), findsNothing);
    });
  });
}
