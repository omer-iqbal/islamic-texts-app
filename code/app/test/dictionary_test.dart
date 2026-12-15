import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:mushaf_study/src/content.dart';
import 'package:mushaf_study/src/dictionary.dart';
import 'package:mushaf_study/src/salmone.dart';
import 'package:mushaf_study/src/settings.dart';
import 'package:mushaf_study/src/word.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:sqflite_common_ffi/sqflite_ffi.dart';

/// The dictionary file with three Salmone articles: ktb (1), fdr, which the source
/// misprints for gdr (2), and jEf (3), which holds the word jaEfar.
Future<Database> dictionaryDb() async {
  final db = await databaseFactoryFfiNoIsolate.openDatabase(inMemoryDatabasePath);
  await db.execute(
    'CREATE TABLE salmone_entry (id INTEGER PRIMARY KEY, root_key TEXT, root_ar TEXT, source_ar TEXT, page TEXT)',
  );
  await db.execute(
    'CREATE TABLE salmone_segment (id INTEGER PRIMARY KEY, entry_id INT, seq INT, page TEXT, body_html TEXT)',
  );
  await db.execute('CREATE TABLE salmone_root_link (root_bw TEXT, entry_id INT, segment_id INT, rule TEXT)');
  for (final (id, key, source) in [(1, 'ktb', null), (2, 'fdr', '\u0641\u062F\u0631'), (3, 'jEf', null)]) {
    await db.insert('salmone_entry', {
      'id': id,
      'root_key': key,
      'root_ar': 'R$id',
      'source_ar': source,
      'page': '84$id',
    });
  }
  for (final (id, entry, seq, html) in [
    (
      11,
      1,
      1,
      '<span class="tei-form"><span class="ar orth" lang="ar">K</span></span> <span class="tei-itype">U</span>, '
          '<span class="sense" data-type="" data-n="a"></span> Wrote. '
          '<span class="sense" data-type="" data-n="b"></span> Was a scribe.',
    ),
    (12, 1, 2, 'Second passage.'),
    (21, 2, 1, 'Deceived.'),
    (31, 3, 1, 'Small stream.'),
    (32, 3, 2, 'Jafar.'),
    (33, 3, 3, 'Jafari.'),
  ]) {
    await db.insert('salmone_segment', {'id': id, 'entry_id': entry, 'seq': seq, 'page': '9$id', 'body_html': html});
  }
  for (final (root, entry, segment) in [('ktb', 1, null), ('gdr', 2, null), ('jEfr', 3, 33), ('jEfr', 3, 32)]) {
    await db.insert('salmone_root_link', {'root_bw': root, 'entry_id': entry, 'segment_id': segment, 'rule': 'x'});
  }
  return db;
}

/// Only what the word and dictionary screens ask of Content.
class FakeContent implements Content {
  FakeContent(this.dictionaries, this.source);
  final Database? dictionaries;
  final String source; // where the word's root comes from: QAC (Quran) or analyser (hadith)

  @override
  Future<Database?> lane() async => dictionaries;

  @override
  Future<List<LaneEntry>> laneEntries(String rootBw) async => [
    LaneEntry('R', 'x', '2590', [(1, null, 'Lane on $rootBw.')]),
  ];

  @override
  Future<List<LanePassage>> wordPassages(String wordKey) async => [];

  @override
  Future<WordData> word(String wordKey) async =>
      WordData(wordKey, 'W', const [Segment('STEM', 'W', 'V', 'Verb', [], null, 'R')], [('ktb', 'R', source, true)]);

  @override
  dynamic noSuchMethod(Invocation invocation) => super.noSuchMethod(invocation);
}

void main() {
  late Database db;
  late Settings settings;

  setUp(() async {
    SharedPreferences.setMockInitialValues({});
    settings = await Settings.load();
    db = await dictionaryDb();
  });
  tearDown(() => db.close());

  Future<void> pump(WidgetTester tester, Widget home) async {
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
    await tester.pumpAndSettle();
  }

  test('a root finds its whole article', () async {
    final e = (await salmoneEntries(db, 'ktb')).single;
    expect((e.rootAr, e.page, e.passages.length, e.partial, e.sourceAr), ('R1', '841', 2, false, null));
  });

  test('a word inside another root\'s article: only its passages, in order, with their page', () async {
    final e = (await salmoneEntries(db, 'jEfr')).single;
    expect(e.passages, ['Jafar.', 'Jafari.']);
    expect((e.partial, e.page), (true, '932'));
  });

  test('no entry, and a build without the dictionaries', () async {
    expect(await salmoneEntries(db, 'xyz'), isEmpty);
    expect(await salmoneEntries(null, 'ktb'), isEmpty);
  });

  testWidgets('Lane and Salmone are tabs for the same root', (tester) async {
    await pump(tester, DictionaryScreen(content: FakeContent(db, 'QAC'), rootBw: 'ktb', rootAr: 'R'));
    expect(find.textContaining('Lane on ktb', findRichText: true), findsOneWidget);
    expect(
      tester.getCenter(find.byKey(const ValueKey('tab_lane'))).dx,
      lessThan(tester.getCenter(find.byKey(const ValueKey('tab_salmone'))).dx),
    );
    await tester.tap(find.byKey(const ValueKey('tab_salmone')));
    await tester.pumpAndSettle();
    expect(find.textContaining('(Salmone 841)'), findsOneWidget);
    // each sense on its own line, after its letter
    expect(find.textContaining('a Wrote.\nb Was a scribe.', findRichText: true), findsOneWidget);
    expect(find.textContaining('Second passage.', findRichText: true), findsOneWidget);
    expect(find.textContaining('misprints'), findsNothing);
  });

  testWidgets('an article with a misprinted root says so', (tester) async {
    await pump(tester, SalmoneView(entries: await tester.runAsync(() => salmoneEntries(db, 'gdr'))));
    expect(find.textContaining('misprints this root', findRichText: true), findsOneWidget);
  });

  testWidgets('a root Salmone does not have', (tester) async {
    await pump(
      tester,
      DictionaryScreen(content: FakeContent(db, 'QAC'), rootBw: 'xyz', rootAr: 'R', tab: DictionaryTab.salmone),
    );
    expect(find.text('Salmone has no entry for this root.'), findsOneWidget);
  });

  for (final (key, source) in [('2:79:3', 'QAC'), ('bukhari:1#5', 'analyser')]) {
    testWidgets('the word screen opens Salmone for $key ($source root)', (tester) async {
      await pump(tester, WordScreen(content: FakeContent(db, source), wordKeys: [key], index: 0));
      await tester.tap(find.byKey(const ValueKey('salmone_ktb')));
      await tester.pumpAndSettle();
      expect(find.textContaining('(Salmone 841)'), findsOneWidget);
      await tester.tap(find.byKey(const ValueKey('tab_lane')));
      await tester.pumpAndSettle();
      expect(find.textContaining('Lane on ktb', findRichText: true), findsOneWidget);
    });
  }
}
