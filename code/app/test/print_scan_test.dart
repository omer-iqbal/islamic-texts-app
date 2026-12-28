import 'dart:io';

import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:mushaf_study/src/content.dart';
import 'package:mushaf_study/src/hadith.dart';
import 'package:mushaf_study/src/print_scan.dart';
import 'package:mushaf_study/src/settings.dart';
import 'package:path/path.dart' as p;
import 'package:shared_preferences/shared_preferences.dart';
import 'package:sqflite_common_ffi/sqflite_ffi.dart';

import 'commentary_test.dart' as hc;
import 'edits_own_test.dart' as own;
import 'mushaf_choice_test.dart' as base;
import 'notes_test.dart' as notes;

/// scan_db.py's tables, made up: print [printId] volume 1, pp. 2-100, in a PDF in a folder.
Future<void> addScans(
  Database db,
  String printId, {
  bool pages = false,
  String reprint = '',
  String earlier = '',
}) async {
  await db.execute(
    'CREATE TABLE IF NOT EXISTS print_scan (print_id TEXT, kind TEXT, vol INTEGER, first_page INTEGER, '
    'last_page INTEGER, item TEXT, file TEXT, gap INTEGER, evidence_first INTEGER, evidence_last INTEGER, '
    'pages_tested INTEGER, pages_agreeing INTEGER, how TEXT, chosen_by TEXT, chosen_on TEXT, '
    'reprint TEXT NOT NULL, earlier_printing TEXT NOT NULL, PRIMARY KEY (print_id, vol, first_page))',
  );
  await db.insert('print_scan', {
    'print_id': printId,
    'kind': 'x',
    'vol': 1,
    'first_page': 2,
    'last_page': 100,
    'item': 'some-item',
    'file': 'Folder A/part 01',
    'gap': -1,
    'evidence_first': 2,
    'evidence_last': 100,
    'pages_tested': 99,
    'pages_agreeing': 99,
    'how': 'ocr',
    'chosen_by': 'omer-Iqbal',
    'chosen_on': '2026-12-23',
    'reprint': reprint,
    'earlier_printing': earlier,
  });
  if (pages) {
    await db.execute(
      'CREATE TABLE print_scan_page (print_id TEXT, key TEXT PRIMARY KEY, vol INTEGER, page INTEGER, how TEXT)',
    );
    await db.insert('print_scan_page', {'print_id': printId, 'key': '$printId:1', 'vol': 1, 'page': 7, 'how': 'ocr'});
  }
}

void main() {
  test('the address: folders kept, each part quoted; no file for an item with one PDF', () {
    expect(
      scanUri('some-item', 'Folder A/part 01', 99).toString(),
      'https://archive.org/details/some-item/Folder%20A/part%2001/page/n99/mode/1up',
    );
    expect(scanUri('16241406', '', 631).toString(), 'https://archive.org/details/16241406/page/n631/mode/1up');
    expect(scanUri('i', '\u0634\u0631\u062d 01', 3).path, '/details/i/%D8%B4%D8%B1%D8%AD%2001/page/n3/mode/1up');
  });

  group('lookups', () {
    late Database db;
    setUp(() async => db = await databaseFactoryFfiNoIsolate.openDatabase(inMemoryDatabasePath));
    tearDown(() => db.close());

    test('a page inside a row; none outside it or without the table', () async {
      expect(await printScan(db, 'f:x', 1, 10), isNull);
      await addScans(db, 'f:x');
      final s = (await printScan(db, 'f:x', 1, 10))!;
      expect((s.leaf, s.label, s.file), (9, 'vol. 1, p. 10', 'Folder A/part 01'));
      expect(await printScan(db, 'f:x', 1, 101), isNull);
      expect(await printScan(db, 'f:x', 2, 10), isNull);
      expect((await recordScan(db, 'f:x', '1:10'))!.leaf, 9);
      expect(await recordScan(db, 'f:x', null), isNull);
      expect(await recordScan(db, 'f:x', 'intro'), isNull);
    });

    test('which printing a reprint or an earlier printing is; empty for our own printing', () async {
      await addScans(db, 'f:x');
      await addScans(db, 'f:y', reprint: '4th printing, 1994');
      expect((await printScan(db, 'f:x', 1, 10))!.reprint, '');
      expect((await printScan(db, 'f:y', 1, 10))!.reprint, '4th printing, 1994');
      await addScans(db, 'f:z', earlier: '1st printing, 1929');
      final z = (await printScan(db, 'f:z', 1, 10))!;
      expect((z.reprint, z.earlier, z.printing), ('', '1st printing, 1929', ' (earlier printing)'));
    });

    test("a hadith's page: the scan's (print_scan_page), else ours; none when left out", () async {
      await db.execute('CREATE TABLE hadith (key TEXT PRIMARY KEY, vol INTEGER, page INTEGER)');
      await db.insert('hadith', {'key': 'malik:1', 'vol': 1, 'page': 5});
      await db.insert('hadith', {'key': 'malik:2', 'vol': 1, 'page': 6});
      await addScans(db, 'malik');
      expect((await hadithScan(db, 'malik:1'))!.page, 5, reason: 'no print_scan_page: our page');
      await db.execute(
        'CREATE TABLE print_scan_page (print_id TEXT, key TEXT PRIMARY KEY, vol INTEGER, page INTEGER, how TEXT)',
      );
      await db.insert('print_scan_page', {'print_id': 'malik', 'key': 'malik:1', 'vol': 1, 'page': 7, 'how': 'ocr'});
      expect((await hadithScan(db, 'malik:1'))!.page, 7);
      expect(await hadithScan(db, 'malik:2'), isNull, reason: 'left out of print_scan_page');
      // a collection with no pages in print_scan_page: our page (issue 100: Musnad Ahmad, al-Darimi)
      await db.insert('hadith', {'key': 'sunan-darimi:1', 'vol': 1, 'page': 50});
      await addScans(db, 'sunan-darimi');
      expect((await hadithScan(db, 'sunan-darimi:1'))!.page, 50);
    });
  });

  group('screens', () {
    late Directory dir;
    late Database db, hadith, commentary;
    late Settings settings;
    late Content content;
    final opened = <String>[];

    setUp(() async {
      SharedPreferences.setMockInitialValues({});
      settings = await Settings.load();
      dir = await Directory.systemTemp.createTemp('print_scan_test');
      db = await notes.makeDb();
      hadith = await own.makeHadithDb(p.join(dir.path, 'hadith.sqlite'), db);
      commentary = await hc.commentaryDb();
      await addScans(hadith, 'bukhari', pages: true);
      await addScans(commentary, hc.ed);
      content = await Content.forTest(
        db,
        await SharedPreferences.getInstance(),
        base.surahs,
        hadith: hadith,
        commentary: commentary,
      );
      opened.clear();
      TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger.setMockMethodCallHandler(
        const MethodChannel('mushaf_study/open'),
        (call) async {
          opened.add(call.arguments as String);
          return true;
        },
      );
    });
    tearDown(() async {
      TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger.setMockMethodCallHandler(
        const MethodChannel('mushaf_study/open'),
        null,
      );
      await commentary.close();
      await hadith.close();
      await db.close();
      await dir.delete(recursive: true);
    });

    Future<void> settle(WidgetTester tester) async {
      for (var i = 0; i < 5; i++) {
        await tester.runAsync(() => Future<void>.delayed(const Duration(milliseconds: 20)));
        await tester.pumpAndSettle();
      }
    }

    testWidgets("the hadith's page and a record's page open their scans", (tester) async {
      tester.view.physicalSize = const Size(500, 2000);
      tester.view.devicePixelRatio = 1;
      addTearDown(tester.view.reset);
      await tester.pumpWidget(
        SettingsScope(
          settings: settings,
          child: MaterialApp(
            theme: themeFor(Palette.light, Brightness.light),
            home: HadithScreen(
              content: content,
              collection: const HadithCollection('bukhari', '', 'Sahih al-Bukhari'),
              book: const HadithBook(1, '1', '', 'Revelation', 1, '1', '1'),
              keys: const ['bukhari:1'],
              index: 0,
            ),
          ),
        ),
      );
      await settle(tester);
      expect(find.text('Open the print \u00B7 vol. 1, p. 7'), findsOneWidget);
      await tester.tap(find.byKey(const ValueKey('print_scan_link')));
      await settle(tester);
      expect(opened, ['https://archive.org/details/some-item/Folder%20A/part%2001/page/n6/mode/1up']);

      await tester.tap(find.byKey(const ValueKey('commentary_1')));
      await settle(tester);
      expect(find.text('Open the print \u00B7 vol. 1, p. 9'), findsOneWidget);
      await tester.tap(find.byKey(const ValueKey('print_scan_link')).last);
      await settle(tester);
      expect(opened.last, 'https://archive.org/details/some-item/Folder%20A/part%2001/page/n8/mode/1up');
    });

    testWidgets('another printing is labelled, on the link and under it; our own is not', (tester) async {
      await addScans(hadith, 'nasai', reprint: '4th printing, 1994');
      await addScans(commentary, 'minhaj:x', earlier: '1st printing, 1929');
      await tester.pumpWidget(
        MaterialApp(
          home: Scaffold(
            body: Column(
              children: [
                PrintScanLink(scan: printScan(hadith, 'nasai', 1, 7)),
                PrintScanLink(key: const ValueKey('ours'), scan: printScan(hadith, 'bukhari', 1, 8)),
                PrintScanLink(key: const ValueKey('earlier'), scan: printScan(commentary, 'minhaj:x', 1, 9)),
              ],
            ),
          ),
        ),
      );
      await settle(tester);
      expect(find.text('Open the print \u00B7 vol. 1, p. 7 (reprint)'), findsOneWidget);
      expect(find.text('The scan is a later reprint with the same pages: 4th printing, 1994.'), findsOneWidget);
      expect(find.text('Open the print \u00B7 vol. 1, p. 8'), findsOneWidget);
      expect(find.text('Open the print \u00B7 vol. 1, p. 9 (earlier printing)'), findsOneWidget);
      expect(find.text('The scan is an earlier printing with the same pages: 1st printing, 1929.'), findsOneWidget);
      expect(find.byKey(const ValueKey('print_scan_printing')), findsNWidgets(2));
      await tester.tap(find.byKey(const ValueKey('print_scan_link')).first);
      await settle(tester);
      expect(opened, ['https://archive.org/details/some-item/Folder%20A/part%2001/page/n6/mode/1up']);
    });

    testWidgets('no scan, no link; a browser that cannot open says so', (tester) async {
      await commentary.delete('print_scan');
      await hadith.delete('print_scan');
      await tester.pumpWidget(
        MaterialApp(
          home: Scaffold(
            body: Column(
              children: [
                PrintScanLink(scan: printScan(hadith, 'bukhari', 1, 7)),
                PrintScanLink(
                  key: const ValueKey('fake'),
                  scan: Future.value(const PrintScan(vol: 1, page: 3, item: 'i', file: '', gap: 0)),
                ),
              ],
            ),
          ),
        ),
      );
      await settle(tester);
      expect(find.byKey(const ValueKey('print_scan_link')), findsOneWidget);
      TestDefaultBinaryMessengerBinding.instance.defaultBinaryMessenger.setMockMethodCallHandler(
        const MethodChannel('mushaf_study/open'),
        (call) async => false,
      );
      await tester.tap(find.byKey(const ValueKey('print_scan_link')));
      await settle(tester);
      expect(find.text('The browser could not be opened.'), findsOneWidget);
    });
  });
}
