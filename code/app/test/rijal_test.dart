import 'package:flutter/gestures.dart' show TapGestureRecognizer;
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:mushaf_study/src/rijal/rijal.dart';
import 'package:mushaf_study/src/rijal/rijal_screens.dart';
import 'package:mushaf_study/src/settings.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:sqflite_common_ffi/sqflite_ffi.dart';

const ed = 'book-x:print-1';

// Made-up letters and words, never a book's.
const alif = '\u0627', ba = '\u0628', mim = '\u0645', nun = '\u0646', ra = '\u0631', dal = '\u062F';
const nafil = '\u0646\u0627\u0641\u0644'; // a made-up name
const samrad = '\u0633\u0645\u0631\u062F';
const ibn = '\u0627\u0628\u0646';
const bin = '\u0628\u0646';

/// r03_rijal_db.py's tables with one made-up edition: a heading, two entries (the second with a
/// reading of the other edition in brackets, over two pages) and a cross-reference.
Future<Database> rijalDb() async {
  final db = await databaseFactoryFfiNoIsolate.openDatabase(inMemoryDatabasePath);
  await db.execute(
    'CREATE TABLE rijal_edition (edition_id TEXT PRIMARY KEY, book TEXT, edition TEXT, title TEXT, author TEXT, '
    'editor TEXT, publisher TEXT, printing TEXT, cite_as TEXT, copy_id TEXT, doc TEXT)',
  );
  await db.execute(
    'CREATE TABLE rijal_entry (key TEXT PRIMARY KEY, edition_id TEXT, place TEXT, seq INTEGER, kind TEXT, '
    'number TEXT, page TEXT, last_page TEXT, heads TEXT, note TEXT, text TEXT)',
  );
  await db.execute(
    'CREATE TABLE rijal_name (edition_id TEXT, place TEXT, n INTEGER, part TEXT, kind TEXT, text TEXT, match TEXT)',
  );
  await db.insert('rijal_edition', {
    'edition_id': ed,
    'book': 'book-x',
    'edition': 'print-1',
    'title': 'Book X',
    'author': 'Author X',
    'editor': 'Editor X',
    'publisher': 'P',
    'printing': '1st',
    'cite_as': 'Author X, Book X, p. <page>, no. <number>',
    'copy_id': 'c',
    'doc': '{}',
  });
  Future<void> entry(
    String place,
    int seq,
    String kind,
    String? number,
    String page,
    String last,
    String text, {
    String? note,
  }) => db.insert('rijal_entry', {
    'key': '$ed:$place',
    'edition_id': ed,
    'place': place,
    'seq': seq,
    'kind': kind,
    'number': number,
    'page': page,
    'last_page': last,
    'note': note,
    'text': text,
  });
  await entry('head:5', 1, 'head', null, '5', '5', '<span data-type="title" id=toc-1>$ba$alif$ba</span>');
  await entry('1', 2, 'entry', '1', '5', '5', '1- $nafil $ibn $samrad $mim$nun');
  await entry(
    '2',
    3,
    'entry',
    '2',
    '5',
    '6',
    '2- $samrad [$dal$ra] $ibn $nafil <page n="6"/>$mim$alif',
    note: 'number printed again',
  );
  await entry('ref:2:1', 4, 'ref', null, '6', '6', '[] $ibn $samrad');
  Future<void> name(String place, int n, String part, String kind, String text) => db.insert('rijal_name', {
    'edition_id': ed,
    'place': place,
    'n': n,
    'part': part,
    'kind': kind,
    'text': text,
    'match': rijalMatch(text),
  });
  await name('1', 1, 'head', 'name', '$nafil $ibn $samrad');
  await name('1', 2, 'head', 'ism', nafil);
  await name('2', 1, 'head', 'name', '$samrad $ibn $nafil');
  await name('ref:2:1', 1, 'ref', 'name', '$ibn $samrad');
  return db;
}

void main() {
  sqfliteFfiInit();
  late Database db;
  late Rijal rijal;
  late Settings settings;

  setUp(() async {
    SharedPreferences.setMockInitialValues({});
    settings = await Settings.load();
    db = await rijalDb();
    rijal = Rijal(db);
  });
  tearDown(() async {
    Rijal.debugOpened = null;
    await db.close();
  });

  group('Matching and citing', () {
    test('letters only, as names.csv: hamza seats and alif forms to their letter, no marks or spaces', () {
      expect(rijalMatch('\u0623\u064E\u0628\u064F\u0648 \u0628\u0643\u0631'), '\u0627\u0628\u0648\u0628\u0643\u0631');
      expect(
        rijalMatch('\u0645\u0624\u0645\u0646 \u0645\u0648\u0633\u0649 \u0621'),
        '\u0645\u0648\u0645\u0646\u0645\u0648\u0633\u064A',
      );
      expect(rijalMatch('\u0639\u0640\u0644\u064A 12'), '\u0639\u0644\u064A');
    });

    test('a search finds "bin" also as "ibn"', () {
      expect(rijalSearchForms('$nafil $bin $samrad'), [
        rijalMatch('$nafil $bin $samrad'),
        rijalMatch('$nafil $ibn $samrad'),
      ]);
      expect(rijalSearchForms(nafil), [nafil]);
      expect(rijalSearchForms('  '), isEmpty);
    });

    test('a stored note is said in words; an unknown one as stored', () {
      expect(rijalNote(null), isNull);
      expect(rijalNote('inside a line'), contains('runs this entry on in the line of the entry before'));
      expect(rijalNote('page out of order'), contains('out of its order; the citation leaves it out'));
      expect(rijalNote('number printed again'), contains('likely misprint'));
      expect(rijalNote('something else'), 'something else');
      expect(
        rijalNote('filled from openiti-JK000121: pp. 73-74 and the start of p. 75'),
        "Not in the base copy, and taken from another typing of the same print (OpenITI's JK000121): "
        'pp. 73\u201374 and the start of p. 75. It has no vowel marks.',
      );
    });

    test('a number that differs from the print: said with what the print has, tagged, cited as printed', () {
      const copy = 'number corrected: the copy types 1295; the print has 1259';
      const print = 'number corrected: the print has 1956, a misprint';
      const run = 'second run of 3400-3999 in the print';
      expect(rijalNoteParts('$run; $print'), [run, print]);
      expect(rijalNoteParts(copy), [copy]); // its own '; ' does not split it
      expect(rijalNote(copy, place: '1259', number: '1259'), contains('the copy types 1295; the print has 1259'));
      expect(rijalNote(print, place: '1596', number: '1596'), contains('numbers this entry 1956, a misprint'));
      expect(rijalNote(print, place: '1596', number: '1596'), contains('listed here as 1596'));
      expect(
        rijalNote(run, place: '3400-2', number: '3400'),
        contains('second run: the print has 3400, listed here as 3400-2'),
      );
      expect(
        rijalNote('number used again in the print', place: '6123-3', number: '6123'),
        contains('this one is listed here as 6123-3'),
      );
      expect(rijalTags('$run; $print'), ['second run', 'corrected']);
      expect(rijalTags('number used again in the print'), ['used again']);
      expect(rijalTags('inside a line'), isEmpty);
      expect(rijalNo('3400-2', '3400'), '3400-2');
      expect(rijalNo('3400', '3400'), '3400');
      expect(rijalPrinted('1596', print), '1956');
      expect(rijalPrinted('1259', copy), '1259');
    });

    test("an entry's pages one by one, for its editor's notes", () {
      expect(rijalPageList('6:287', '6:289'), ['6:287', '6:288', '6:289']);
      expect(rijalPageList('6:287', null), ['6:287']);
      expect(rijalPageList('6:540', '7:5'), ['6:540', '7:5']);
      expect(rijalPageList(null), isEmpty);
    });

    test("an OpenITI typing's markup is hidden, the text and page markers kept", () {
      const page73 = '<page n="73"/>', page74 = '<page n="74"/>';
      final stored =
          '$page73# $nafil $samrad\n~~$bin | $nafil | $page74 | $samrad\n# $ibn ms001 $nafil . | <page n="75"/>\n'
          '### | $samrad\n$nafil $bin\n';
      expect(
        rijalShown(stored),
        '$page73$nafil $samrad $bin $nafil $page74 $samrad\n$ibn $nafil . <page n="75"/>\n$samrad\n$nafil $bin\n',
      );
      expect(rijalShown('$nafil [$bin] $samrad\n'), '$nafil [$bin] $samrad\n'); // a Shamela text is untouched
    });

    test('the citation: one page or a range; a cross-reference has no number', () async {
      final e = (await rijal.editions()).single;
      expect(rijalCitation(e, (await rijal.entry(ed, '1'))!), 'Author X, Book X, p. 5, no. 1.');
      expect(rijalCitation(e, (await rijal.entry(ed, '2'))!), 'Author X, Book X, pp. 5\u20136, no. 2.');
      expect(rijalCitation(e, (await rijal.entry(ed, 'ref:2:1'))!), 'Author X, Book X, p. 6.');
    });

    test("front matter: named by its first heading; a part from Shamela's copy is said in words", () async {
      expect(
        rijalFrontTitle('<page n="1:5"/><span data-type=\'title\' id=toc-3>$nafil  $samrad</span>\n$ibn'),
        '$nafil $samrad',
      );
      expect(rijalFrontTitle('<page n="1:1"/>$nafil'), '');
      expect(
        rijalNote("from shamela4-1616: the editors' study"),
        contains(
          "Not in the base copy: the editors' study, taken as it is from Shamela's copy of the same print (book 1616).",
        ),
      );
      Future<void> front(String place, int seq, String text) => db.insert('rijal_entry', {
        'key': '$ed:$place',
        'edition_id': ed,
        'place': place,
        'seq': seq,
        'kind': 'front',
        'page': '1:1',
        'last_page': '1:1',
        'text': text,
      });
      await front('front:1:1', -1, '<page n="1:1"/>$nafil');
      await front('front:1:1-2', 0, "<span data-type='title' id=toc-1>$samrad $ibn</span>\n$nafil");
      final rows = await rijal.rows(ed);
      expect(
        [for (final r in rows.take(3)) (r.place, r.name, r.opens)],
        [('front:1:1', '', true), ('front:1:1-2', '$samrad $ibn', true), ('head:5', '$ba$alif$ba', false)],
      );
      expect((await rijal.step(ed, -1, 1, front: true))?.place, 'front:1:1-2');
      expect(await rijal.step(ed, 0, 1, front: true), isNull);
      expect((await rijal.step(ed, 0, 1))?.place, '1');
    });

    test('pages in a book of volumes: volume:page, a range within a volume or across two', () {
      expect(rijalPages('1:189'), '1:189');
      expect(rijalPages('1:189', '1:189'), '1:189');
      expect(rijalPages('1:189', '1:190'), '1:189\u2013190');
      expect(rijalPages('1:697', '2:5'), '1:697\u20132:5');
      expect(rijalPages('73', '76'), 'pp. 73\u201376');
      expect(rijalPages(null), 'p. ?');
      const e = RijalEdition('b:e', 'b', 'Book Y', 'A', 'E', 'Author Y, Book Y, <page>, no. <number>');
      expect(
        rijalCitation(e, const RijalEntry('7', 9, 'entry', '7', '2:5', '2:6', null, '')),
        'Author Y, Book Y, 2:5\u20136, no. 7.',
      );
    });

    test('rows in reading order with their names; a search by any letters of a name', () async {
      final rows = await rijal.rows(ed);
      expect(
        [for (final r in rows) (r.place, r.kind, r.name)],
        [
          ('head:5', 'head', '$ba$alif$ba'),
          ('1', 'entry', '$nafil $ibn $samrad'),
          ('2', 'entry', '$samrad $ibn $nafil'),
          ('ref:2:1', 'ref', '$ibn $samrad'),
        ],
      );
      expect(await rijal.search(ed, '$bin $samrad'), {'1', 'ref:2:1'});
      expect(await rijal.search(ed, samrad), {'1', '2', 'ref:2:1'});
      expect((await rijal.step(ed, 2, -1)), isNull);
      expect((await rijal.step(ed, 3, 1))!.place, 'ref:2:1');
    });
  });

  group('Screens', () {
    Future<void> settle(WidgetTester tester) async {
      for (var i = 0; i < 5; i++) {
        await tester.runAsync(() => Future<void>.delayed(const Duration(milliseconds: 20)));
        await tester.pumpAndSettle();
      }
    }

    Future<void> pump(WidgetTester tester, Widget home) async {
      tester.view.physicalSize = const Size(500, 1600);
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

    TapGestureRecognizer? bracketTap(WidgetTester tester, String shown) {
      TapGestureRecognizer? out;
      for (final t in tester.widgetList<RichText>(find.byType(RichText))) {
        t.text.visitChildren((s) {
          if (s is TextSpan && s.text == shown && s.recognizer is TapGestureRecognizer) {
            out = s.recognizer as TapGestureRecognizer;
            return false;
          }
          return true;
        });
      }
      return out;
    }

    testWidgets('a home tile for each edition, none without the database', (tester) async {
      Widget tile(String key, String ar, String en, VoidCallback onTap) =>
          ListTile(key: ValueKey(key), title: Text(ar), subtitle: Text(en), onTap: onTap);
      Rijal.debugOpened = Future.value(null);
      await pump(tester, const Scaffold(body: RijalTiles(tile: _tile)));
      expect(find.byType(ListTile), findsNothing);
      Rijal.debugOpened = Future.value(rijal);
      await pump(
        tester,
        Scaffold(
          body: RijalTiles(key: UniqueKey(), tile: tile),
        ),
      );
      expect(find.byKey(const ValueKey('home_rijal_book-x')), findsOneWidget);
      await tester.tap(find.byKey(const ValueKey('home_rijal_book-x')));
      await settle(tester);
      expect(find.byType(RijalBookScreen), findsOneWidget);
    });

    testWidgets('the list, searched by name and by number, opens an entry', (tester) async {
      final e = (await tester.runAsync(rijal.editions))!.single;
      await pump(tester, RijalBookScreen(rijal: rijal, edition: e));
      expect(find.text('2 entries, 1 cross-references \u00B7 Author X, ed. Editor X'), findsOneWidget);
      expect(find.byKey(const ValueKey('rijal_1')), findsOneWidget);
      expect(find.text('No. 2 \u00B7 p. 5'), findsOneWidget);
      expect(find.text('Cross-reference \u00B7 p. 6'), findsOneWidget);

      await tester.enterText(find.byKey(const ValueKey('rijal_search')), '$bin $samrad');
      await settle(tester);
      expect(find.text('2 found'), findsOneWidget);
      expect(find.byKey(const ValueKey('rijal_2')), findsNothing);

      await tester.enterText(find.byKey(const ValueKey('rijal_search')), '\u0662');
      await settle(tester);
      expect(find.text('1 found'), findsOneWidget);
      expect(find.byKey(const ValueKey('rijal_2')), findsOneWidget);

      await tester.tap(find.byKey(const ValueKey('rijal_2')));
      await settle(tester);
      expect(find.byType(RijalEntryScreen), findsOneWidget);
      expect(find.text('Author X, Book X, pp. 5\u20136, no. 2.'), findsOneWidget);
    });

    testWidgets("corrections in the list and the entry; the editor's footnotes of its pages", (tester) async {
      await tester.runAsync(() async {
        await db.execute('CREATE TABLE rijal_editor (edition_id TEXT, page TEXT, text TEXT)');
        await db.insert('rijal_editor', {'edition_id': ed, 'page': '7', 'text': '(1) $nafil $samrad'});
        for (final (place, seq, number, note) in [
          ('3', 5, '3', 'number corrected: the print has 9, a misprint'),
          ('3-2', 6, '3', 'second run of 3-4 in the print'),
        ]) {
          await db.insert('rijal_entry', {
            'key': '$ed:$place',
            'edition_id': ed,
            'place': place,
            'seq': seq,
            'kind': 'entry',
            'number': number,
            'page': '7',
            'last_page': '7',
            'note': note,
            'text': '$number- $nafil (1)',
          });
        }
      });
      final e = (await tester.runAsync(rijal.editions))!.single;
      await pump(tester, RijalBookScreen(rijal: rijal, edition: e));
      expect(find.text('No. 3 \u00B7 corrected \u00B7 p. 7'), findsOneWidget);
      expect(find.text('No. 3-2 \u00B7 second run \u00B7 p. 7'), findsOneWidget);

      await tester.tap(find.byKey(const ValueKey('rijal_3')));
      await settle(tester);
      expect(find.text('Author X, Book X, p. 7, no. 9.'), findsOneWidget); // cited as printed
      expect(find.textContaining('listed here as 3'), findsOneWidget);
      expect(find.byKey(const ValueKey('rijal_editor_7')), findsNothing); // closed until tapped
      await tester.tap(find.byKey(const ValueKey('rijal_editor')));
      await settle(tester);
      expect(find.byKey(const ValueKey('rijal_editor_7')), findsOneWidget);
      expect(find.textContaining(samrad, findRichText: true), findsOneWidget);

      await tester.tap(find.byKey(const ValueKey('rijal_after')));
      await settle(tester);
      expect(find.text('No. 3-2'), findsOneWidget); // the app bar
      expect(find.textContaining('listed here as 3-2'), findsOneWidget);
    });

    testWidgets('an entry: its note, page label, brackets explained on a tap, and the entries around it', (
      tester,
    ) async {
      final e = (await tester.runAsync(rijal.editions))!.single;
      final r = (await tester.runAsync(() => rijal.entry(ed, '2')))!;
      await pump(tester, RijalEntryScreen(rijal: rijal, edition: e, entry: r));
      expect(find.byKey(const ValueKey('rijal_note')), findsOneWidget);
      expect(find.textContaining('\u20396\u203A', findRichText: true), findsOneWidget);
      expect(find.textContaining('<page', findRichText: true), findsNothing);

      bracketTap(tester, '[$dal$ra]')!.onTap!();
      await tester.pump();
      expect(find.text(variantNote), findsOneWidget);

      await tester.tap(find.byKey(const ValueKey('rijal_before')));
      await settle(tester);
      expect(find.text('Author X, Book X, p. 5, no. 1.'), findsOneWidget);
      expect(find.byKey(const ValueKey('rijal_before')), findsNothing); // a heading is not an entry

      await tester.tap(find.byKey(const ValueKey('rijal_after')));
      await settle(tester);
      await tester.tap(find.byKey(const ValueKey('rijal_after')));
      await settle(tester);
      expect(find.text('Author X, Book X, p. 6.'), findsOneWidget);
      expect(find.byKey(const ValueKey('rijal_after')), findsNothing);
      bracketTap(tester, '[]')!.onTap!();
      await tester.pumpAndSettle(); // the first note slides out, then this one in
      expect(find.text(unnumberedNote), findsOneWidget);
    });
  });
}

Widget _tile(String key, String ar, String en, VoidCallback onTap) => ListTile(key: ValueKey(key), title: Text(ar));
