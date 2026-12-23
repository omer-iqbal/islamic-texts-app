import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:mushaf_study/src/content.dart';
import 'package:mushaf_study/src/dictionary.dart';
import 'package:mushaf_study/src/dictionary_order.dart';
import 'package:mushaf_study/src/lisan.dart';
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
  await lisanTables(db);
  await shamelaTables(db);
  return db;
}

/// al-Mufradat and al-Nihaya (d13), made-up text. al-Mufradat's ktb (1:5) cites two verses, the second
/// for the word 2:2:2. al-Nihaya's ktb (2:7) quotes a hadith whose word bukhari:1#5 it explains, and a
/// note mark; its entry ktbx holds only its title, its text in ktb (text_in).
Future<void> shamelaTables(Database db) async {
  await db.execute(
    'CREATE TABLE shamela_dict_record (book TEXT, place TEXT, seq INT, kind TEXT, root_bw TEXT, vol INT, page INT, '
    'last_vol INT, last_page INT, text_in TEXT, text TEXT)',
  );
  await db.execute('CREATE TABLE shamela_dict_note (book TEXT, place TEXT, vol INT, page INT, text TEXT)');
  await db.execute('CREATE TABLE shamela_dict_root_link (book TEXT, root_bw TEXT, rank INT, place TEXT, rule TEXT)');
  await db.execute('CREATE TABLE shamela_dict_quran_word (book TEXT, word_key TEXT, place TEXT, ref INT)');
  await db.execute(
    'CREATE TABLE shamela_dict_hadith_word (book TEXT, hadith_key TEXT, position INT, place TEXT, quote INT, rule TEXT)',
  );
  for (final (book, place, seq, vol, page, textIn, text) in [
    (
      'mufradat',
      'ktb',
      1,
      1,
      5,
      null,
      '<span data-type="title" id=toc-1>\u0643\u062A\u0628</span>\nFIRST [AB/ \u0661]\nSECOND [AB/ \u0662- \u0663]\n',
    ),
    ('nihaya', 'ktbx', 1, 2, 7, 'ktb', '<span data-type="title" id=toc-2>(KTBX)</span>\n'),
    (
      'nihaya',
      'ktb',
      2,
      2,
      7,
      null,
      '<span data-type="title" id=toc-3>(\u0643\u062A\u0628)</span>\nIN A HADITH \u00ABQUOTED WORDS\u00BB AND \u00AB\u0661\u00BB\n',
    ),
  ]) {
    await db.insert('shamela_dict_record', {
      'book': book,
      'place': place,
      'seq': seq,
      'kind': 'entry',
      'root_bw': place,
      'vol': vol,
      'page': page,
      'last_vol': vol,
      'last_page': page,
      'text_in': textIn,
      'text': text,
    });
  }
  await db.insert('shamela_dict_note', {
    'book': 'nihaya',
    'place': 'editor:2:7',
    'vol': 2,
    'page': 7,
    'text': '(\u0661) NOTE-N\n',
  });
  for (final (book, rank, place) in [('mufradat', 1, 'ktb'), ('nihaya', 1, 'ktbx'), ('nihaya', 2, 'ktb')]) {
    await db.insert('shamela_dict_root_link', {
      'book': book,
      'root_bw': 'ktb',
      'rank': rank,
      'place': place,
      'rule': 'exact',
    });
  }
  await db.insert('shamela_dict_quran_word', {'book': 'mufradat', 'word_key': '2:2:2', 'place': 'ktb', 'ref': 2});
  await db.insert('shamela_dict_hadith_word', {
    'book': 'nihaya',
    'hadith_key': 'bukhari:1',
    'position': 5,
    'place': 'ktb',
    'quote': 1,
    'rule': 'whole',
  });
}

/// Lisan (d04): ktb on pages 1:3-4 with a note mark on each page, and ktb-2 on 2:9; dEw and dEy both
/// linked to dEA; Elm, whose word ('ilm) occurs three times after its heading, the last after many
/// paragraphs. d05: Lisan explains the lemma L2 of ktb at FIVE in ktb-2. Made-up text.
Future<void> lisanTables(Database db) async {
  await db.execute(
    'CREATE TABLE lisan_record (place TEXT PRIMARY KEY, seq INT, kind TEXT, root_bw TEXT, vol INT, page INT, '
    'last_vol INT, last_page INT, copies TEXT, text TEXT)',
  );
  await db.execute('CREATE TABLE lisan_note (place TEXT PRIMARY KEY, vol INT, page INT, text TEXT)');
  await db.execute('CREATE TABLE lisan_root_link (root_bw TEXT, rank INT, place TEXT, rule TEXT)');
  await db.execute(
    'CREATE TABLE lisan_word (root_bw TEXT, lemma_ar TEXT, place TEXT, occurrence INT, word TEXT, rule TEXT)',
  );
  await db.insert('lisan_word', {
    'root_bw': 'ktb',
    'lemma_ar': 'L2',
    'place': 'ktb-2',
    'occurrence': 1,
    'word': 'FIVE',
    'rule': 'head',
  });
  for (final (place, seq, vol, page, last, copies, text) in [
    (
      'ktb',
      1,
      1,
      3,
      4,
      'shamela4',
      '\u0643\u062A\u0628: ONE \u00AB\u0661\u00BB\n<page n="1:4"/>TWO \u00AB\u0661\u00BB\n',
    ),
    ('ktb-2', 2, 2, 9, 9, 'jk;shamela4', 'THREE\n~~FOUR ms12\n# FIVE\n'),
    ('dEA', 3, 14, 20, 20, 'shamela4', 'SIX\n'),
    ('Elm', 4, 3, 1, 2, 'shamela4', elmText),
  ]) {
    await db.insert('lisan_record', {
      'place': place,
      'seq': seq,
      'kind': 'entry',
      'root_bw': place,
      'vol': vol,
      'page': page,
      'last_vol': vol,
      'last_page': last,
      'copies': copies,
      'text': text,
    });
  }
  for (final (place, text) in [
    ('editor:1:3', '(\u0661). NOTE-A\n(\u0662). NOTE-B\n'),
    ('editor:1:4', '(\u0661). NOTE-C\ngoes on\n'),
  ]) {
    await db.insert('lisan_note', {'place': place, 'vol': 1, 'page': 3, 'text': text});
  }
  for (final (root, rank, place) in [
    ('ktb', 1, 'ktb'),
    ('ktb', 2, 'ktb-2'),
    ('dEw', 1, 'dEA'),
    ('dEy', 1, 'dEA'),
    ('Elm', 1, 'Elm'),
  ]) {
    await db.insert('lisan_root_link', {'root_bw': root, 'rank': rank, 'place': place, 'rule': 'exact'});
  }
}

const ilm = '\u0639\u0644\u0645'; // 'ilm, bare
// The heading, then wa-l-'ilm, 'ilm, sixty other paragraphs, and bi-l-'ilm.
final elmText =
    '$ilm: A\n\u0648\u0627\u0644$ilm: B $ilm C\n${[for (var i = 0; i < 60; i++) 'FILLER $i\n'].join()}'
    'END \u0628\u0627\u0644$ilm\n';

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

/// A long Lane entry: 60 passages, "Passage 1." to "Passage 60.", ids 1 to 60.
class LongLane extends FakeContent {
  LongLane(super.dictionaries, super.source);

  @override
  Future<List<LaneEntry>> laneEntries(String rootBw) async => [
    LaneEntry('R', 'x', '2590', [
      for (var i = 1; i <= 60; i++) (i, null, 'Passage $i. ${'Words of the passage. ' * 4}'),
    ]),
  ];
}

/// A word with one Lane passage, linked at its sense A2 (a reviewed link of script 07).
class SenseLane extends FakeContent {
  SenseLane(super.dictionaries, super.source);

  @override
  Future<List<LanePassage>> wordPassages(String wordKey) async => [
    const LanePassage(
      7,
      'R',
      '12',
      'Head. <span class="sense" data-type="A" data-n="1">-A1-</span> first meaning. '
          '<span class="sense" data-type="A" data-n="2">-A2-</span> second meaning.',
      'override',
      sense: 'A2',
    ),
  ];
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

  testWidgets("a full entry opens at the word's passage, with the passages before it above", (tester) async {
    await pump(tester, DictionaryScreen(content: LongLane(db, 'QAC'), rootBw: 'ktb', rootAr: 'R', marked: const {50}));
    expect(find.byKey(const ValueKey('lane_passage_50')), findsOneWidget);
    expect(tester.getTopLeft(find.byKey(const ValueKey('lane_passage_50'))).dy, lessThan(200));
    expect(find.textContaining('(Lane 2590)'), findsNothing); // the heading is far above
    await tester.drag(find.byKey(const ValueKey('lane_passage_50')), const Offset(0, 300));
    await tester.pumpAndSettle();
    expect(find.byKey(const ValueKey('lane_passage_49')), findsOneWidget); // the one before, right above
    expect(
      tester.getTopLeft(find.byKey(const ValueKey('lane_passage_49'))).dy,
      lessThan(tester.getTopLeft(find.byKey(const ValueKey('lane_passage_50'))).dy),
    );
  });

  testWidgets('without a marked passage, the full entry opens at its top', (tester) async {
    await pump(tester, DictionaryScreen(content: LongLane(db, 'QAC'), rootBw: 'ktb', rootAr: 'R'));
    expect(find.textContaining('(Lane 2590)'), findsOneWidget);
    expect(find.byKey(const ValueKey('lane_passage_50')), findsNothing);
  });

  testWidgets("Salmone's article opens at the word's passage too", (tester) async {
    final entries = [
      SalmoneEntry('R1', '841', [for (var i = 1; i <= 60; i++) (i, 'Salmone passage $i. ${'More words here. ' * 4}')]),
    ];
    await pump(tester, SalmoneView(entries: entries, marked: const {40}));
    expect(find.byKey(const ValueKey('salmone_passage_40')), findsOneWidget);
    expect(find.textContaining('(Salmone 841)'), findsNothing);
    await pump(tester, SalmoneView(entries: entries));
    expect(find.textContaining('(Salmone 841)'), findsOneWidget);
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
    // the whole article, opened at the word's first passage (12), with the word's own passages marked;
    // the passage before it (11) is above, a scroll away
    await tester.tap(find.byKey(const ValueKey('salmone_ktb')));
    await tester.pumpAndSettle();
    expect(says('Wrote.'), findsNothing);
    await tester.drag(find.byKey(const ValueKey('salmone_passage_12')), const Offset(0, 300));
    await tester.pumpAndSettle();
    expect(says('Wrote.'), findsOneWidget);
    expect(
      [for (final p in tester.widgetList<MarkedPassage>(find.byType(MarkedPassage))) p.marked],
      [false, true, true],
    );
  });

  testWidgets("a link to a sense shows Lane's passage from that sense, and says so", (tester) async {
    await pump(tester, WordScreen(content: SenseLane(db, 'QAC'), wordKeys: const ['2:2:2'], index: 0));
    expect(says('\u2026 A2 second meaning.'), findsOneWidget);
    expect(says('first meaning'), findsNothing);
    expect(find.textContaining('from its sense A2'), findsOneWidget);
  });

  testWidgets("the word screen shows the dictionaries in the reader's order", (tester) async {
    double top(Finder f) => tester.getTopLeft(f).dy;
    await pumpWord(tester, stem('L1'));
    expect(top(find.byType(SalmoneWordSection)), lessThan(top(find.text("Lane's Lexicon"))));
    expect(top(find.text("Lane's Lexicon")), lessThan(top(find.byType(LisanWordSection))));
    settings.dictionaryOrder = ['lisan', 'lane', 'salmone'];
    await tester.pumpAndSettle();
    expect(top(find.byType(LisanWordSection)), lessThan(top(find.text("Lane's Lexicon"))));
    expect(top(find.text("Lane's Lexicon")), lessThan(top(find.byType(SalmoneWordSection))));
  });

  testWidgets('Settings: the dictionaries are reordered by their handles', (tester) async {
    await pump(tester, const Scaffold(body: SingleChildScrollView(child: DictionaryOrderControl())));
    await tester.tap(find.byKey(const ValueKey('dictionary_order_list')));
    await tester.pumpAndSettle();
    await tester.timedDrag(
      find.byKey(const ValueKey('dictionary_order_drag_lisan')),
      const Offset(0, -150),
      const Duration(milliseconds: 400),
    );
    await tester.pumpAndSettle();
    expect(settings.dictionaryOrder, ['lisan', 'salmone', 'lane', 'mufradat', 'nihaya']);
    expect(find.textContaining('Lis\u0101n al-\u02BFArab, Salmone'), findsOneWidget); // the row's summary
  });

  test('the dictionary order always has each dictionary once', () {
    expect(settings.dictionaryOrder, ['salmone', 'lane', 'lisan', 'mufradat', 'nihaya']);
    settings.dictionaryOrder = ['lane', 'gone', 'lane'];
    expect(settings.dictionaryOrder, ['lane', 'salmone', 'lisan', 'mufradat', 'nihaya']);
    // an order saved before al-Mufradat and al-Nihaya came keeps its own and has them at the end
    settings.dictionaryOrder = ['lisan', 'lane', 'salmone'];
    expect(settings.dictionaryOrder, ['lisan', 'lane', 'salmone', 'mufradat', 'nihaya']);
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
  test("Lisan: a root's entries in the book's order, each with the notes its marks refer to", () async {
    final e = await lisanEntries(db, 'ktb');
    expect([for (final x in e) (x.place, x.pages, x.fromOtherCopy)], [('ktb', '1:3-4', false), ('ktb-2', '2:9', true)]);
    // the mark on 1:3 is its note 1, not note 2; the mark on 1:4 is that page's note 1, with its second line
    expect(e[0].notes, [('1:3', '(\u0661). NOTE-A'), ('1:4', '(\u0661). NOTE-C goes on')]);
    expect([for (final x in await lisanEntries(db, 'dEy')) x.place], ['dEA']);
    expect(await lisanEntries(db, 'xyz'), isEmpty);
    expect(await lisanEntries(null, 'ktb'), isEmpty);
  });

  test("Lisan: only the copies' markup is hidden", () {
    expect(lisanParagraphs('three\n~~four ms12\n# five\n\n'), ['three four', 'five']);
    expect(lisanNoteMarks('a \u00AB1\u00BB <page n="1:4"/> b \u00AB\u0662\u00BB', '1:3'), {
      '1:3': {1},
      '1:4': {2},
    });
    expect(forHafs(String.fromCharCodes(const [0x0628, 0x0622])), String.fromCharCodes(const [0x0628, 0x0627, 0x0653]));
    expect(digits('\u0661\u0662'), 12);
    expect(lisanNotes('(1). a\nb\n(\u0662). c'), [(1, '(1). a b'), (2, '(\u0662). c')]);
    final span = lisanSpan('x <page n="1:4"/>y \u00AB\u0661\u00BB<b>', const TextStyle(), const Color(0xFF000000));
    expect(span.toPlainText(), 'x  \u20391:4\u203A y (\u0661)');
  });

  testWidgets('Lisan is the third tab: the entries of the root, then their notes', (tester) async {
    await pump(
      tester,
      DictionaryScreen(content: FakeContent(db, 'QAC'), rootBw: 'ktb', rootAr: 'R', tab: DictionaryTab.lisan),
    );
    expect(
      tester.getCenter(find.byKey(const ValueKey('tab_salmone'))).dx,
      lessThan(tester.getCenter(find.byKey(const ValueKey('tab_lisan'))).dx),
    );
    expect(find.byKey(const ValueKey('lisan_entry_ktb')), findsOneWidget);
    expect(find.textContaining('ONE', findRichText: true), findsOneWidget);
    expect(find.textContaining('NOTE-A', findRichText: true), findsOneWidget);
    expect(find.textContaining('NOTE-B', findRichText: true), findsNothing);
    await tester.scrollUntilVisible(
      find.byKey(const ValueKey('lisan_entry_ktb-2')),
      200,
      scrollable: find.descendant(of: find.byKey(const ValueKey('lisan')), matching: find.byType(Scrollable)).first,
    );
    expect(find.textContaining('another typing', findRichText: true), findsOneWidget);
    expect(find.textContaining('ms12', findRichText: true), findsNothing);
  });

  test('Lisan: the place where it explains a word, or every occurrence of the word', () async {
    final e = await lisanEntries(db, 'Elm');
    final all = lisanMarks(e, const LisanFocus(lemma: '\u0639\u0650\u0644\u0652\u0645'));
    expect([for (final m in all) (m.paragraph, m.end - m.start)], [(1, 6), (1, 3), (62, 6)]);
    final k = await lisanEntries(db, 'ktb');
    final place = (await lisanPlaces(db, [('ktb', 'L2'), ('ktb', 'L1')]))['ktb']!;
    expect((place.place, place.occurrence, place.word), ('ktb-2', 1, 'FIVE'));
    expect([for (final m in lisanMarks(k, LisanFocus(place: place))) (m.entry, m.paragraph, m.start)], [(1, 1, 0)]);
    expect(lisanMarks(k, const LisanFocus(place: LisanPlace('ktb-2', 2, 'FIVE'))), isEmpty);
    expect(await lisanPlaces(db, [('ktb', 'L1')]), isEmpty);
    // the Quran's spellings of hamza, as the dictionaries write them
    expect(usualSpelling('\u0642\u0631\u0621\u0627\u0646'), '\u0642\u0631\u0622\u0646');
    expect(lisanTokenIs('\u0641\u0628\u0627\u0644$ilm', {ilm}), isTrue);
    expect(lisanTokenIs('\u0645$ilm', {ilm}), isFalse);
    final span = lisanSpan('ab <page n="1:4"/>cd', const TextStyle(), const Color(0xFF000000), marks: [(18, 20)]);
    expect(span.toPlainText(), 'ab  \u20391:4\u203A cd');
  });

  Future<void> pumpLisan(WidgetTester tester, String root, LisanFocus focus) => pump(
    tester,
    DictionaryScreen(
      content: FakeContent(db, 'QAC'),
      rootBw: root,
      rootAr: 'R',
      tab: DictionaryTab.lisan,
      lisanFocus: focus,
    ),
  );
  bool onScreen(WidgetTester tester, Finder f) {
    final r = tester.getRect(f);
    return r.top >= 0 && r.bottom <= tester.view.physicalSize.height / tester.view.devicePixelRatio;
  }

  testWidgets("Lisan marks each occurrence of the word, and goes from one to the next", (tester) async {
    await pumpLisan(tester, 'Elm', const LisanFocus(lemma: ilm));
    final label = find.byKey(const ValueKey('lisan_bar_label'));
    expect(tester.widget<Text>(label).data, 'The word 1 of 3 in Lis\u0101n');
    final last = find.textContaining('END', findRichText: true);
    expect(onScreen(tester, last), isFalse); // sixty paragraphs further down
    await tester.tap(find.byKey(const ValueKey('lisan_previous')));
    await tester.pumpAndSettle();
    expect(tester.widget<Text>(label).data, 'The word 3 of 3 in Lis\u0101n');
    expect(onScreen(tester, last), isTrue);
    await tester.tap(find.byKey(const ValueKey('lisan_next')));
    await tester.pumpAndSettle();
    expect(tester.widget<Text>(label).data, 'The word 1 of 3 in Lis\u0101n');
  });

  testWidgets('Lisan opens at the place where it explains the word', (tester) async {
    await pumpLisan(tester, 'ktb', const LisanFocus(place: LisanPlace('ktb-2', 1, 'FIVE'), lemma: 'L2'));
    expect(find.text('Lis\u0101n explains the word here'), findsOneWidget);
    expect(find.byKey(const ValueKey('lisan_next')), findsNothing);
    expect(onScreen(tester, find.textContaining('FIVE', findRichText: true)), isTrue);
  });

  testWidgets('without a focus, no bar', (tester) async {
    await pump(
      tester,
      DictionaryScreen(content: FakeContent(db, 'QAC'), rootBw: 'Elm', rootAr: 'R', tab: DictionaryTab.lisan),
    );
    expect(find.byKey(const ValueKey('lisan_bar')), findsNothing);
  });

  testWidgets('a root Lisan does not have', (tester) async {
    await pump(
      tester,
      DictionaryScreen(content: FakeContent(db, 'QAC'), rootBw: 'xyz', rootAr: 'R', tab: DictionaryTab.lisan),
    );
    expect(find.textContaining('No Lis\u0101n entry'), findsOneWidget);
  });

  testWidgets("the word screen lists the root's Lisan entries and opens them", (tester) async {
    await pumpWord(tester, stem('L1'));
    final button = find.byKey(const ValueKey('lisan_ktb'));
    await tester.scrollUntilVisible(
      button,
      200,
      scrollable: find.descendant(of: find.byKey(const ValueKey('word')), matching: find.byType(Scrollable)).first,
    );
    expect(find.textContaining('entries on 1:3-4, 2:9'), findsOneWidget);
    await tester.ensureVisible(button);
    await tester.pumpAndSettle();
    await tester.tap(button);
    await tester.pumpAndSettle();
    expect(find.byKey(const ValueKey('lisan_entry_ktb')), findsOneWidget);
    expect(find.byKey(const ValueKey('lisan_bar')), findsNothing); // the word L1 does not occur
  });

  testWidgets('the word screen says where Lisan explains the word, and opens there', (tester) async {
    await pumpWord(tester, stem('L2'));
    final button = find.byKey(const ValueKey('lisan_ktb'));
    await tester.scrollUntilVisible(
      button,
      200,
      scrollable: find.descendant(of: find.byKey(const ValueKey('word')), matching: find.byType(Scrollable)).first,
    );
    expect(find.textContaining('explains this word in the entry on 2:9'), findsOneWidget);
    await tester.ensureVisible(button);
    await tester.pumpAndSettle();
    await tester.tap(button);
    await tester.pumpAndSettle();
    expect(find.text('Lis\u0101n explains the word here'), findsOneWidget);
  });
}
