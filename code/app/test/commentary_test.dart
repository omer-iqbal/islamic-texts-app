import 'dart:io';

import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:mushaf_study/src/commentary.dart';
import 'package:mushaf_study/src/content.dart';
import 'package:mushaf_study/src/hadith.dart';
import 'package:mushaf_study/src/settings.dart';
import 'package:path/path.dart' as p;
import 'package:shared_preferences/shared_preferences.dart';
import 'package:sqflite_common_ffi/sqflite_ffi.dart';

import 'edits_own_test.dart' as own;
import 'mushaf_choice_test.dart' as base;
import 'notes_test.dart' as notes;

const ed = 'f:x';

/// hc_db.py's tables with one made-up work: a heading that is chapter 1's commentary, the record of
/// bukhari:1 over two pages with a footnote marker on each, and a conflict.
Future<Database> commentaryDb() async {
  final db = await databaseFactoryFfiNoIsolate.openDatabase(inMemoryDatabasePath);
  await db.execute(
    'CREATE TABLE hadith_commentary_edition (edition_id TEXT PRIMARY KEY, work TEXT, edition TEXT, collection TEXT, '
    'title TEXT, author TEXT, print TEXT, source TEXT, shamela_id TEXT, pages_sha256 TEXT, left_out TEXT)',
  );
  await db.execute(
    'CREATE TABLE hadith_commentary (key TEXT PRIMARY KEY, edition_id TEXT, collection TEXT, place TEXT, seq INTEGER, '
    'hadith_key TEXT, last_hadith_key TEXT, other_hadith_key TEXT, number TEXT, linked_by TEXT, first_page TEXT, '
    'last_page TEXT, text TEXT)',
  );
  await db.execute(
    'CREATE TABLE hadith_commentary_link (hadith_key TEXT, edition_id TEXT, place TEXT, how TEXT, '
    'PRIMARY KEY (hadith_key, edition_id, place))',
  );
  await db.execute(
    'CREATE TABLE hadith_commentary_editor (key TEXT PRIMARY KEY, edition_id TEXT, place TEXT, page TEXT, text TEXT)',
  );
  await db.execute(
    'CREATE TABLE hadith_commentary_chapter (edition_id TEXT, place TEXT, record TEXT, collection TEXT, '
    'book_no INTEGER, chapter_no INTEGER, title_dice REAL, hadith TEXT, PRIMARY KEY (edition_id, place))',
  );
  await db.insert('hadith_commentary_edition', {
    'edition_id': ed,
    'work': 'f',
    'edition': 'x',
    'collection': 'bukhari',
    'title': 'Work F',
    'author': 'Author F (d. 852 AH)',
    'print': 'Print F',
    'source': 's',
    'shamela_id': '1',
    'pages_sha256': '',
    'left_out': '',
  });
  Future<void> record(
    String place,
    int seq,
    String? hadith,
    String? number,
    String by,
    String first,
    String last,
    String text, {
    String? other,
    String? lastHadith,
  }) => db.insert('hadith_commentary', {
    'key': '$ed:$place',
    'edition_id': ed,
    'collection': 'bukhari',
    'place': place,
    'seq': seq,
    'hadith_key': hadith,
    'last_hadith_key': lastHadith,
    'other_hadith_key': other,
    'number': number,
    'linked_by': by,
    'first_page': first,
    'last_page': last,
    'text': text,
  });
  await record('head:1', 1, null, null, 'heading', '1:8', '1:8', 'CHAPTER WORDS');
  await record(
    '1',
    2,
    'bukhari:1',
    '\u0661',
    'number_text',
    '1:9',
    '1:10',
    'F ONE (\u00AC1)\n<page n="1:10"/>F TWO (\u00AC\u0662)',
  );
  await record('2', 3, 'bukhari:2', '\u0662', 'conflict', '1:11', '1:11', 'F THREE', other: 'bukhari:3');
  await record('4', 4, 'bukhari:4', '\u0664, \u0665', 'text', '1:12', '1:12', 'F FOUR', lastHadith: 'bukhari:5');
  await db.insert('hadith_commentary_link', {
    'hadith_key': 'bukhari:1',
    'edition_id': ed,
    'place': '1',
    'how': 'record',
  });
  for (final (page, text) in [('1:9', '(1) NOTE NINE'), ('1:10', '(2) NOTE TEN')]) {
    await db.insert('hadith_commentary_editor', {
      'key': '$ed:editor:$page',
      'edition_id': ed,
      'place': 'editor:$page',
      'page': page,
      'text': text,
    });
  }
  await db.insert('hadith_commentary_chapter', {
    'edition_id': ed,
    'place': 'head:1',
    'record': 'head:1',
    'collection': 'bukhari',
    'book_no': 1,
    'chapter_no': 1,
    'title_dice': 0.3,
    'hadith': 'agree',
  });
  return db;
}

/// A chapter whose hadith 6 and 7 the book gives first, then the commentary on each (hc_setout.py).
Future<void> addMatn(Database db) async {
  for (final (place, seq, n, by, page, text) in [
    ('matn:6', 5, 6, 'matn', '1:13', 'MATN SIX'),
    ('matn:7', 6, 7, 'matn', '1:13', 'MATN SEVEN'),
    ('6', 7, 6, 'number_text', '1:14', 'SHARH SIX'),
    ('7', 8, 7, 'number_text', '1:20', 'SHARH SEVEN'),
  ]) {
    await db.insert('hadith_commentary', {
      'key': '$ed:$place',
      'edition_id': ed,
      'collection': 'bukhari',
      'place': place,
      'seq': seq,
      'hadith_key': 'bukhari:$n',
      'number': '$n',
      'linked_by': by,
      'first_page': page,
      'last_page': page,
      'text': text,
    });
    await db.insert('hadith_commentary_link', {
      'hadith_key': 'bukhari:$n',
      'edition_id': ed,
      'place': place,
      'how': by == 'matn' ? 'matn' : 'record',
    });
  }
}

void main() {
  late Directory dir;
  late Database db, hadith, commentary;
  late Settings settings;
  late Content content;

  setUp(() async {
    SharedPreferences.setMockInitialValues({});
    settings = await Settings.load();
    dir = await Directory.systemTemp.createTemp('commentary_test');
    db = await notes.makeDb();
    hadith = await own.makeHadithDb(p.join(dir.path, 'hadith.sqlite'), db);
    commentary = await commentaryDb();
    content = await Content.forTest(
      db,
      await SharedPreferences.getInstance(),
      base.surahs,
      hadith: hadith,
      commentary: commentary,
    );
  });
  tearDown(() async {
    await commentary.close();
    await hadith.close();
    await db.close();
    await dir.delete(recursive: true);
  });

  group('data', () {
    test("each record's label, pages and citation, in the import log's words", () async {
      final r = (await commentaryFor(commentary, 'bukhari:1')).single;
      expect(r.label, 'No. 1 in the print: number and text agree');
      expect(r.pages, 'vol. 1, pp. 9\u201310');
      expect(r.citation, 'Author F (d. 852 AH), Work F (Print F), vol. 1, pp. 9\u201310.');
      final conflict = (await commentaryStep(commentary, r, 1))!;
      expect(conflict.label, "Conflict: numbered 2; its text is 3's");
      final range = (await commentaryStep(commentary, conflict, 1))!;
      expect(range.label, 'Found by its text: the print gives no number of ours (it covers 4\u20135)');
      expect(range.printNumber, '4, 5');
      expect(await commentaryStep(commentary, range, 1), isNull);
      expect(westernDigits('\u0661\u0665\u0664\u0660-x'), '1540-x');
    });

    test("a chapter's commentary and its weaker links; the editor's notes of a page", () async {
      final (c, dice) = (await chapterCommentary(commentary, 'bukhari', 1)).single;
      expect((c.place, chapterLabel(c.chapter, dice)), ('head:1', 'Found by its hadith; the title differs from ours'));
      expect(chapterLabel('agree', 0.9), '');
      expect(chapterLabel('differ', 0.9), 'The title agrees; the hadith after it are in another chapter');
      expect(await editorNotes(commentary, ed, '1:10'), '(2) NOTE TEN');
      expect(await editorNotes(commentary, ed, '1:11'), isNull);
    });
  });

  group("A hadith's text given apart from its commentary", () {
    setUp(() => addMatn(commentary));

    test('one record: the commentary, with the hadith and its own page', () async {
      final r = (await commentaryFor(commentary, 'bukhari:6')).single;
      expect((r.place, r.text, r.firstPage), ('6', 'SHARH SIX', '1:14'));
      expect((r.matn, r.matnPage), ('MATN SIX', '1:13'));
      expect((await commentaryFor(commentary, 'bukhari:1')).single.matn, isNull);
    });

    test('previous and next go from commentary to commentary', () async {
      final six = (await commentaryFor(commentary, 'bukhari:6')).single;
      final seven = (await commentaryStep(commentary, six, 1))!;
      expect((seven.place, seven.matn), ('7', 'MATN SEVEN'));
      expect(await commentaryStep(commentary, seven, 1), isNull);
      expect((await commentaryStep(commentary, six, -1))!.seq, 4, reason: 'not the texts of 6 and 7');
    });

    test('a heading that is only its title is no commentary on the chapter', () async {
      expect(titleOnly('<page n="1:8"/><span data-type="title" id=toc-1>T\nT</span>\n* * *\n'), isTrue);
      expect(titleOnly('<span data-type="title" id=toc-1>T</span>\nWORDS'), isFalse);
      expect(await chapterCommentary(commentary, 'bukhari', 1), hasLength(1));
      await commentary.update(
        'hadith_commentary',
        {'text': '<span data-type="title" id=toc-1>T</span>\n'},
        where: 'place = ?',
        whereArgs: ['head:1'],
      );
      expect(await chapterCommentary(commentary, 'bukhari', 1), isEmpty);
    });
  });

  group('Hadith screen', () {
    // The databases are read for real (sqflite_ffi): let them answer, then draw.
    Future<void> settle(WidgetTester tester) async {
      for (var i = 0; i < 5; i++) {
        await tester.runAsync(() => Future<void>.delayed(const Duration(milliseconds: 20)));
        await tester.pumpAndSettle();
      }
    }

    Future<void> pumpHadith(WidgetTester tester) async {
      tester.view.physicalSize = const Size(500, 2000);
      tester.view.devicePixelRatio = 1;
      addTearDown(tester.view.reset);
      await tester.pumpWidget(
        SettingsScope(
          settings: settings,
          child: MaterialApp(
            theme: themeFor(Palette.light, Brightness.light),
            builder: (context, child) => Directionality(textDirection: TextDirection.rtl, child: child!),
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
    }

    testWidgets("the chapter's commentary, then the hadith's record, each opening its text", (tester) async {
      await pumpHadith(tester);
      final rows = find.descendant(of: find.byKey(const ValueKey('commentary')), matching: find.byType(ListTile));
      expect(
        [for (final r in tester.widgetList<ListTile>(rows)) (r.key as ValueKey).value],
        ['commentary_chapter_head:1', 'commentary_1'],
      );
      expect(find.text('On the chapter \u00B7 Work F'), findsOneWidget);
      expect(find.text('Author F \u00B7 Work F'), findsOneWidget);
      expect(find.text('No. 1 in the print: number and text agree \u00B7 vol. 1, pp. 9\u201310'), findsOneWidget);

      await tester.tap(find.byKey(const ValueKey('commentary_1')));
      await settle(tester);
      expect(find.byType(CommentaryScreen), findsOneWidget);
      expect(find.text('Author F (d. 852 AH), Work F (Print F), vol. 1, pp. 9\u201310.'), findsOneWidget);
      expect(find.textContaining('F ONE', findRichText: true), findsOneWidget);

      // A marker opens the editor's notes of its own page: the record's first, then the marked one.
      await tester.tap(find.byKey(const ValueKey('footnote_1:9_1')));
      await settle(tester);
      expect(find.textContaining('NOTE NINE', findRichText: true), findsOneWidget);
      expect(find.text("The modern editor's notes, vol. 1, p. 9 (note 1); not Author F's"), findsOneWidget);
      Navigator.of(tester.element(find.byKey(const ValueKey('editor_note')))).pop();
      await settle(tester);
      await tester.tap(find.byKey(const ValueKey('footnote_1:10_\u0662')));
      await settle(tester);
      expect(find.textContaining('NOTE TEN', findRichText: true), findsOneWidget);
      expect(find.text("The modern editor's notes, vol. 1, p. 10 (note 2); not Author F's"), findsOneWidget);
      Navigator.of(tester.element(find.byKey(const ValueKey('editor_note')))).pop();
      await settle(tester);

      // Left to right, the arrows not mirrored; a record with no number is named by its pages.
      final before = find.byKey(const ValueKey('commentary_before')),
          after = find.byKey(const ValueKey('commentary_after'));
      expect(tester.getCenter(before).dx, lessThan(tester.getCenter(after).dx));
      expect(Directionality.of(tester.element(find.byIcon(Icons.chevron_left))), TextDirection.ltr);
      expect(find.descendant(of: before, matching: find.text('vol. 1, p. 8')), findsOneWidget);
      expect(find.descendant(of: after, matching: find.text('No. 2')), findsOneWidget);
      await tester.tap(before);
      await settle(tester);
      expect(find.textContaining('CHAPTER WORDS', findRichText: true), findsOneWidget);
      expect(find.byKey(const ValueKey('commentary_before')), findsNothing, reason: 'the first record');
      await tester.tap(find.byKey(const ValueKey('commentary_after')));
      await settle(tester);
      expect(find.textContaining('F ONE', findRichText: true), findsOneWidget);
    });

    testWidgets('previous and next open a record at its top, whatever the length of the one before', (tester) async {
      await addMatn(commentary);
      final long = List.filled(80, 'WORDS').join('\n');
      await commentary.update('hadith_commentary', {'text': long}, where: "place IN ('6', '7')");
      // Its citation is a line longer than the next one's.
      await commentary.update('hadith_commentary', {'last_page': '1:14000000'}, where: "place = '6'");
      final [six, seven] = [
        for (final n in [6, 7]) (await tester.runAsync(() => commentaryFor(commentary, 'bukhari:$n')))!.single,
      ];
      tester.view.physicalSize = const Size(420, 900);
      tester.view.devicePixelRatio = 1;
      addTearDown(tester.view.reset);
      Future<void> open(CommentaryRecord r) async {
        await tester.pumpWidget(const SizedBox());
        await tester.pumpWidget(
          SettingsScope(
            settings: settings,
            child: MaterialApp(
              theme: themeFor(Palette.light, Brightness.light),
              builder: (context, child) => Directionality(textDirection: TextDirection.rtl, child: child!),
              home: CommentaryScreen(db: commentary, record: r),
            ),
          ),
        );
        await settle(tester);
      }

      final citation = find.byKey(const ValueKey('commentary_citation'));
      await open(six);
      final top = tester.getTopLeft(citation).dy;
      final height = tester.getSize(citation).height;
      await open(seven);
      expect(tester.getSize(citation).height, lessThan(height), reason: 'the case this test is for');
      final before = find.byKey(const ValueKey('commentary_before'));
      await tester.scrollUntilVisible(before, 600, scrollable: find.byType(Scrollable).first, maxScrolls: 200);
      await settle(tester);
      await tester.tap(before);
      await settle(tester);
      expect(find.text(six.citation), findsOneWidget);
      expect(tester.getTopLeft(citation).dy, top);
    });

    testWidgets('a hadith with no record says so; a build without commentary has no section', (tester) async {
      await commentary.delete('hadith_commentary_link');
      await pumpHadith(tester);
      expect(find.byKey(const ValueKey('commentary_none')), findsOneWidget);
      await tester.pumpWidget(const SizedBox()); // a new screen, not the old one's state
      content = await Content.forTest(db, await SharedPreferences.getInstance(), base.surahs, hadith: hadith);
      await pumpHadith(tester);
      expect(find.byKey(const ValueKey('commentary')), findsNothing);
    });
  });
}
