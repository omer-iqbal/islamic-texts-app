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
/// misprints for gdr (2), and jEf (3), which holds the word jaEfar. In ktb, the word
/// L1 has an entry (12) and a phrase (13), L2 only a phrase (13), L3 only its verb (11).
Future<Database> dictionaryDb() async {
  final db = await databaseFactoryFfiNoIsolate.openDatabase(inMemoryDatabasePath);
  await db.execute(
    'CREATE TABLE salmone_entry (id INTEGER PRIMARY KEY, root_key TEXT, root_ar TEXT, source_ar TEXT, page TEXT)',
  );
  await db.execute(
    'CREATE TABLE salmone_segment (id INTEGER PRIMARY KEY, entry_id INT, seq INT, page TEXT, body_html TEXT)',
  );
  await db.execute('CREATE TABLE salmone_root_link (root_bw TEXT, entry_id INT, segment_id INT, rule TEXT)');
  await db.execute(
    'CREATE TABLE salmone_word_link (root_bw TEXT, lemma_ar TEXT, kind TEXT, segment_id INT, rule TEXT, rank INT)',
  );
  for (final (lemma, kind, segment, rule, rank) in [
    ('L1', 'W', 13, 'phrase', 2),
    ('L1', 'W', 12, 'headword', 1),
    ('L1', 'V1', 11, 'headword', 1), // the verb written like the noun L1
    ('L2', 'W', 13, 'phrase', 1),
    ('L3', 'A1', 11, 'of_verb', 1),
  ]) {
    await db.insert('salmone_word_link', {
      'root_bw': 'ktb',
      'lemma_ar': lemma,
      'kind': kind,
      'segment_id': segment,
      'rule': rule,
      'rank': rank,
    });
  }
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
    (12, 1, 2, 'Second passage. <span class="measure">[2]</span>'),
    (13, 1, 3, 'A phrase.'),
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
  FakeContent(this.dictionaries, this.source, {this.stem = const Segment('STEM', 'W', 'V', 'Verb', [], null, 'R')});
  final Segment stem;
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
  Future<WordData> word(String wordKey) async => WordData(wordKey, 'W', [stem], [('ktb', 'R', source, true)]);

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
    expect((e.rootAr, e.page, e.passages.length, e.partial, e.sourceAr), ('R1', '841', 3, false, null));
  });

  test('a word inside another root\'s article: only its passages, in order, with their page', () async {
    final e = (await salmoneEntries(db, 'jEfr')).single;
    expect(e.passages, [(32, 'Jafar.'), (33, 'Jafari.')]);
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

  test('the class of a word, as script 09 writes it (the cases of test_09_salmone_word_links.py)', () {
    for (final (pos, codes, want) in [
      ('V', 'STEM|POS:V|PERF|3MS', 'V1'),
      ('V', 'STEM|POS:V|IMPF|(IV)|3MS', 'V4'),
      ('N', 'STEM|POS:N|ACT|PCPL|M', 'A1'),
      ('N', 'STEM|POS:N|PASS|PCPL|(II)|M', 'P2'),
      ('N', 'STEM|POS:N|VN|(VIII)|M', 'N8'),
      ('N', 'STEM|POS:N|M', 'W'),
      ('PN', 'STEM|POS:PN|MS', 'M'),
      ('PN', 'STEM|POS:PN|PASS|PCPL|MS', 'P1'),
    ]) {
      expect(salmoneKind(pos, codes), want, reason: codes);
    }
  });

  Segment stem(String lemma, {String pos = 'N', String codes = 'STEM|POS:N|M'}) =>
      Segment('STEM', 'W', pos, 'x', const [], lemma, 'R', rootBw: 'ktb', codes: codes);

  test('a word finds its own entry first, then its phrases; a verb not its look-alike noun', () async {
    Future<List<(int, String)>> ids(Segment s) async => [
      for (final p in await salmonePassages(db, [s])) (p.id, p.rule),
    ];
    expect(await ids(stem('L1')), [(12, 'headword'), (13, 'phrase')]);
    expect(await ids(stem('L1', pos: 'V', codes: 'STEM|POS:V|PERF')), [(11, 'headword')]);
    expect(await ids(stem('L9')), isEmpty);
    expect(await salmonePassages(null, [stem('L1')]), isEmpty);
  });

  Future<void> pumpWord(WidgetTester tester, Segment s) => pump(
    tester,
    WordScreen(
      content: FakeContent(db, 'QAC', stem: s),
      wordKeys: const ['2:2:2'],
      index: 0,
    ),
  );
  Finder says(String s) => find.textContaining(s, findRichText: true);

  testWidgets("the word screen shows Salmone's entry for the word alone, above Lane", (tester) async {
    await pumpWord(tester, stem('L1'));
    expect(says('Second passage.'), findsOneWidget);
    expect(says('[2]'), findsNothing); // the measure number is stored, not shown
    expect(says('Wrote.'), findsNothing);
    expect(tester.getTopLeft(find.text('Phrases')).dy, lessThan(tester.getTopLeft(says('A phrase.')).dy));
    expect(
      tester.getTopLeft(find.byKey(const ValueKey('salmone_ktb'))).dy,
      lessThan(tester.getTopLeft(find.text("Lane's Lexicon")).dy),
    );
    // the whole article, with the word's own passages marked
    await tester.tap(find.byKey(const ValueKey('salmone_ktb')));
    await tester.pumpAndSettle();
    expect(says('Wrote.'), findsOneWidget);
    expect(
      [for (final p in tester.widgetList<MarkedPassage>(find.byType(MarkedPassage))) p.marked],
      [false, true, true],
    );
  });

  testWidgets('a word that Salmone gives only in a phrase', (tester) async {
    await pumpWord(tester, stem('L2'));
    expect(says('A phrase.'), findsOneWidget);
    expect(find.textContaining('No entry for this word alone'), findsOneWidget);
  });

  testWidgets("a participle with no entry of its own shows its verb's, and says so", (tester) async {
    await pumpWord(tester, stem('L3', codes: 'STEM|POS:N|ACT|PCPL|M'));
    expect(says('Wrote.'), findsOneWidget);
    expect(find.textContaining("this is its verb's entry"), findsOneWidget);
    expect(find.text('Phrases'), findsNothing);
  });

  testWidgets('a word that Salmone does not have', (tester) async {
    await pumpWord(tester, stem('L9'));
    expect(find.text('No entry for this exact word; see the full entry.'), findsOneWidget);
    expect(find.byKey(const ValueKey('salmone_ktb')), findsOneWidget);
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
