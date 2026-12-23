import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:mushaf_study/src/dictionary.dart';
import 'package:mushaf_study/src/lisan.dart';
import 'package:mushaf_study/src/settings.dart';
import 'package:mushaf_study/src/shamela_dict.dart';
import 'package:mushaf_study/src/word.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:sqflite_common_ffi/sqflite_ffi.dart';

import 'dictionary_test.dart' show FakeContent, dictionaryDb;

/// al-Mufradat and al-Nihaya: the tables of dictionary_test.dart's shamelaTables, made-up text.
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

  Finder says(String s) => find.textContaining(s, findRichText: true);

  test("a root's entries in the book's order; a title-only entry is the record its text is in, once", () async {
    final m = await shamelaEntries(db, mufradat, 'ktb');
    expect([for (final e in m) (e.place, e.pages)], [('ktb', '1:5')]);
    final n = await shamelaEntries(db, nihaya, 'ktb');
    expect([for (final e in n) e.place], ['ktb']);
    expect(n.single.notes, [('2:7', '(\u0661) NOTE-N')]);
    expect(await shamelaEntries(db, nihaya, 'xyz'), isEmpty);
    expect(await shamelaEntries(null, nihaya, 'ktb'), isEmpty);
    expect(await shamelaHeads(db, nihaya, ['ktb']), {
      'ktb': [('ktb', '2:7')],
    });
  });

  test('where the book quotes the verse or hadith of a word', () async {
    expect(await shamelaQuotes(db, mufradat, '2:2:2'), [('ktb', 2)]);
    expect(await shamelaQuotes(db, nihaya, 'bukhari:1#5'), [('ktb', 1)]);
    expect(await shamelaQuotes(db, nihaya, 'bukhari:1#6'), isEmpty);
    expect(quoteFor(mufradat, [('ktb', '1:5')], [('ktb', 2)])?.n, 2);
    expect(quoteFor(mufradat, [('other', '1:9')], [('ktb', 2)]), isNull);
  });

  test("the n-th reference is marked, counted on the record's whole text", () async {
    final e = await shamelaEntries(db, mufradat, 'ktb');
    final marks = quoteMarks(e, LisanQuote('ktb', mufradat.pattern, 2));
    expect(marks.length, 1);
    final p = lisanParagraphs(e.single.text)[marks.single.paragraph];
    expect(p.substring(marks.single.start, marks.single.end), '[AB/ \u0662- \u0663]');
    expect(quoteMarks(e, LisanQuote('ktb', mufradat.pattern, 3)), isEmpty);
    // the copy's title tag is the heading: drawn, not its markup
    final span = lisanSpan(
      lisanParagraphs(e.single.text).first,
      const TextStyle(),
      const Color(0xFF000000),
      first: true,
    );
    expect(span.toPlainText(), '\u0643\u062A\u0628');
  });

  testWidgets('al-Mufradat and al-Nihaya are the fourth and fifth tabs', (tester) async {
    await pump(
      tester,
      DictionaryScreen(content: FakeContent(db, 'QAC'), rootBw: 'ktb', rootAr: 'R', tab: DictionaryTab.nihaya),
    );
    double x(String k) => tester.getCenter(find.byKey(ValueKey(k))).dx;
    expect(x('tab_lisan'), lessThan(x('tab_mufradat')));
    expect(x('tab_mufradat'), lessThan(x('tab_nihaya')));
    expect(find.byKey(const ValueKey('nihaya_entry_ktb')), findsOneWidget);
    expect(says('QUOTED WORDS'), findsOneWidget);
    expect(says('NOTE-N'), findsOneWidget);
    expect(find.byKey(const ValueKey('nihaya_bar')), findsNothing); // no focus
  });

  testWidgets("a Quran word: al-Mufradat says it quotes the verse, and opens at that reference", (tester) async {
    await pump(tester, WordScreen(content: FakeContent(db, 'QAC'), wordKeys: const ['2:2:2'], index: 0));
    final button = find.byKey(const ValueKey('mufradat_ktb'));
    await tester.scrollUntilVisible(
      find.byKey(const ValueKey('nihaya_line_ktb')),
      200,
      scrollable: find.descendant(of: find.byKey(const ValueKey('word')), matching: find.byType(Scrollable)).first,
    );
    expect(says('Ibn al-Ath\u012Br, entry on 2:7'), findsOneWidget); // no quotation for a Quran word
    await tester.ensureVisible(button);
    await tester.pumpAndSettle();
    expect(says('al-R\u0101ghib quotes this verse in the entry on 1:5'), findsOneWidget);
    await tester.tap(button);
    await tester.pumpAndSettle();
    expect(find.text('al-R\u0101ghib explains the word here'), findsOneWidget);
  });

  testWidgets('a hadith word: al-Nihaya says it quotes the hadith, and opens there', (tester) async {
    await pump(tester, WordScreen(content: FakeContent(db, 'analyser'), wordKeys: const ['bukhari:1#5'], index: 0));
    final button = find.byKey(const ValueKey('nihaya_ktb'));
    await tester.scrollUntilVisible(
      button,
      200,
      scrollable: find.descendant(of: find.byKey(const ValueKey('word')), matching: find.byType(Scrollable)).first,
    );
    expect(says('Ibn al-Ath\u012Br quotes this hadith in the entry on 2:7'), findsOneWidget);
    await tester.ensureVisible(button);
    await tester.pumpAndSettle();
    await tester.tap(button);
    await tester.pumpAndSettle();
    expect(find.text('Ibn al-Ath\u012Br explains the word here'), findsOneWidget);
  });
}
