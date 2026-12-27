import 'dart:async';
import 'dart:io';

import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:mushaf_study/src/content.dart';
import 'package:mushaf_study/src/contextual/contextual_screen.dart';
import 'package:mushaf_study/src/contextual/contextual_settings.dart';
import 'package:mushaf_study/src/contextual/divisions.dart';
import 'package:mushaf_study/src/contextual/quran_open.dart';
import 'package:mushaf_study/src/contextual/unit_band.dart';
import 'package:mushaf_study/src/mushaf_choice/edition.dart';
import 'package:mushaf_study/src/settings.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:sqflite_common_ffi/sqflite_ffi.dart';

/// Two surahs (7 and 10 ayahs), three rukus (1:1-7, 2:1-5, 2:6-10), and a
/// second division whose middle unit runs across the surah end (1:5-2:3).
const surahs = [Surah(1, 7, true, 1, 'A', 'First', 'The first'), Surah(2, 10, false, 2, 'B', 'Second', 'The second')];

Future<Database> makeDb() async {
  final db = await databaseFactoryFfiNoIsolate.openDatabase(inMemoryDatabasePath);
  await db.execute('CREATE TABLE ayah (surah_no INT, ayah_no INT)');
  await db.execute(
    'CREATE TABLE word (word_id INTEGER PRIMARY KEY, surah_no INT, ayah_no INT, word_position INT, kind TEXT)',
  );
  await db.execute(
    'CREATE TABLE mushaf_word (mushaf_id TEXT, word_id INT, page INT, line INT, text TEXT, glyph TEXT, '
    'PRIMARY KEY (mushaf_id, word_id))',
  );
  await db.execute(
    'CREATE TABLE edition (edition_id TEXT, kind TEXT, language TEXT, direction TEXT, notes_edition_id TEXT, '
    'duplicate_of TEXT)',
  );
  await db.execute(
    'CREATE TABLE quran_commentary (edition_id TEXT, seq INT, first_word_id INT, last_word_id INT, note_no TEXT, '
    'text TEXT)',
  );
  await db.execute('CREATE TABLE edition_name (edition_id TEXT, language TEXT, name TEXT, author TEXT)');
  await db.execute('CREATE TABLE quran_translation_text (edition_id TEXT, surah_no INT, ayah_no INT, text TEXT)');
  await db.execute('CREATE TABLE division (division_id TEXT, name TEXT, mushaf_id TEXT, source TEXT, sort INT)');
  await db.execute(
    'CREATE TABLE division_unit (division_id TEXT, seq INT, first_surah_no INT, first_ayah_no INT, '
    'last_surah_no INT, last_ayah_no INT)',
  );
  await db.execute('CREATE TABLE division_unit_name (division_id TEXT, seq INT, language TEXT, name TEXT)');
  final b = db.batch();
  for (final s in surahs) {
    for (var a = 1; a <= s.ayahCount; a++) {
      b.insert('ayah', {'surah_no': s.id, 'ayah_no': a});
      final id = s.id * 100 + a * 2;
      b.insert('word', {'word_id': id, 'surah_no': s.id, 'ayah_no': a, 'word_position': 1, 'kind': 'word'});
      b.insert('word', {'word_id': id + 1, 'surah_no': s.id, 'ayah_no': a, 'word_position': 2, 'kind': 'ayah_end'});
      final mp = s.id == 1 ? 1 : (a <= 5 ? 2 : 3);
      b.insert('mushaf_word', {'mushaf_id': 'madinah', 'word_id': id, 'page': mp, 'line': 1, 'text': 'w${s.id}.$a'});
      b.insert('mushaf_word', {'mushaf_id': 'madinah', 'word_id': id + 1, 'page': mp, 'line': 1, 'text': '($a)'});
      // IndoPak pages break elsewhere: surah 2 from ayah 4 on is its page 3.
      final ip = s.id == 1 ? 1 : (a < 4 ? 2 : 3);
      b.insert('mushaf_word', {'mushaf_id': 'indopak', 'word_id': id, 'page': ip, 'line': 1, 'text': 'i${s.id}.$a'});
      b.insert('mushaf_word', {'mushaf_id': 'indopak', 'word_id': id + 1, 'page': ip, 'line': 1, 'text': 'e$a'});
      b.insert('quran_translation_text', {
        'edition_id': 'en.sahih',
        'surah_no': s.id,
        'ayah_no': a,
        'text': 'sahih ${s.id}:$a',
      });
      b.insert('quran_translation_text', {
        'edition_id': 'en.arberry',
        'surah_no': s.id,
        'ayah_no': a,
        'text': 'pick ${s.id}:$a',
      });
      b.insert('quran_translation_text', {
        'edition_id': 'ur.x',
        'surah_no': s.id,
        'ayah_no': a,
        'text': 'urdu ${s.id}:$a',
      });
    }
  }
  for (final (id, kind, lang, dir, author) in [
    ('en.sahih', 'translation', 'en', 'ltr', 'Saheeh International'),
    ('en.arberry', 'translation', 'en', 'ltr', 'Pickthall'),
    ('ur.x', 'translation', 'ur', 'rtl', 'Urdu one'),
    ('en.notes', 'commentary', 'en', 'ltr', 'Not a translation'), // not listed
  ]) {
    b.insert('edition', {'edition_id': id, 'kind': kind, 'language': lang, 'direction': dir});
    b.insert('edition_name', {'edition_id': id, 'language': 'en', 'name': id, 'author': author});
  }
  b.insert('edition_name', {'edition_id': 'ur.x', 'language': 'ur', 'name': 'x', 'author': 'not shown'});
  b.insert('division', {'division_id': 'ruku', 'name': 'ruku', 'source': 'test', 'sort': 0});
  b.insert('division', {'division_id': 'other', 'name': 'section', 'source': 'test', 'sort': 1});
  // a mushaf's juz: a division, but not a reading unit of the Contextual view
  b.insert('division', {'division_id': 'madinah_juz', 'name': 'juz', 'mushaf_id': 'madinah', 'source': 't', 'sort': 2});
  b.insert('division', {'division_id': 'indopak_juz', 'name': 'juz', 'mushaf_id': 'indopak', 'source': 't', 'sort': 2});
  b.insert('division_unit_name', {'division_id': 'other', 'seq': 2, 'language': 'ur', 'name': 'not shown'});
  for (final (d, seq, s1, a1, s2, a2, t) in [
    ('madinah_juz', 1, 1, 1, 2, 7, null),
    ('madinah_juz', 2, 2, 8, 2, 10, null),
    ('indopak_juz', 1, 1, 1, 2, 5, null),
    ('indopak_juz', 2, 2, 6, 2, 10, null),
    ('ruku', 1, 1, 1, 1, 7, null),
    ('ruku', 2, 2, 1, 2, 5, null),
    ('ruku', 3, 2, 6, 2, 10, null),
    ('other', 1, 1, 1, 1, 4, null),
    ('other', 2, 1, 5, 2, 3, 'Across'),
    ('other', 3, 2, 4, 2, 10, null),
  ]) {
    b.insert('division_unit', {
      'division_id': d,
      'seq': seq,
      'first_surah_no': s1,
      'first_ayah_no': a1,
      'last_surah_no': s2,
      'last_ayah_no': a2,
    });
    if (t != null) b.insert('division_unit_name', {'division_id': d, 'seq': seq, 'language': 'en', 'name': t});
  }
  await b.commit(noResult: true);
  return db;
}

void main() {
  late Database db;
  late SqlContextSource source;
  late Settings settings;

  setUp(() async {
    SharedPreferences.setMockInitialValues({});
    settings = await Settings.load();
    db = await makeDb();
    source = SqlContextSource(db, surahs);
  });
  tearDown(() => db.close());

  group('divisions data', () {
    test('units, keys and the unit of an ayah', () async {
      final ds = await source.divisions();
      // the mushaf's juz division is not a reading unit
      expect([for (final d in ds) d.id], ['ruku', 'other']);
      expect([for (final d in ds) (d.name, d.unitName)], [('Ruku', 'Ruku'), ('Section', 'Section')]);
      expect([for (final u in ds[1].units) u.title], [null, 'Across', null]); // the English title only
      expect(
        [divisionLabel('juz'), divisionLabel('hizb_quarter'), divisionLabel('ruku')],
        ['Juz', 'Hizb quarter', 'Ruku'],
      );
      final ruku = ds.first;
      expect([for (final u in ruku.units) (u.first, u.last)], [(0, 6), (7, 11), (12, 16)]);
      expect(ruku.unitAt(0).seq, 1);
      expect(ruku.unitAt(6).seq, 1);
      expect(ruku.unitAt(7).seq, 2);
      expect(ruku.unitAt(16).seq, 3);
      expect(ruku.unit(2)!.key, 'ruku:2');
      expect(ruku.unit(2)!.label, 'Ruku 2');
      expect(ruku.unit(4), isNull);
      expect(parseUnitKey('ruku:12'), ('ruku', 12));
      expect(parseUnitKey('ruku'), isNull);
      expect(unitTitle(ruku.unit(2)!, surahs), 'Ruku 2 · Second 1–5');
      expect(unitTitle(ds[1].unit(2)!, surahs), 'Section 2 · First 5 – Second 3');
    });

    test("a unit's place in the Quran and in its surah, and its juz in each mushaf", () async {
      final ds = await source.divisions();
      String place(int d, int seq) => unitPlace(ds[d].unit(seq)!, source.index);
      expect(place(0, 1), 'Ruku 1/3 in Quran  ·  1/1 in surah');
      expect(place(0, 2), 'Ruku 2/3 in Quran  ·  1/2 in surah');
      expect(place(0, 3), 'Ruku 3/3 in Quran  ·  2/2 in surah');
      expect(place(1, 2), 'Section 2/3 in Quran', reason: 'it runs into the next surah');
      final madinah = await source.juzStarts(), indopak = await source.juzStarts(MushafEdition.indopak);
      expect([for (final u in ds[0].units) unitJuz(u, madinah)], ['Juz 1', 'Juz 1', 'Juz 1–2']);
      expect([for (final u in ds[0].units) unitJuz(u, indopak)], ['Juz 1', 'Juz 1', 'Juz 2']);
      expect(unitJuz(ds[0].unit(1)!, const []), isNull);
    });

    test('ayahs with only the chosen translations, also across a surah end', () async {
      final ds = await source.divisions();
      final ayahs = await source.ayahs(ds[1].unit(2)!, ['en.arberry']);
      expect([for (final a in ayahs) a.key], ['1:5', '1:6', '1:7', '2:1', '2:2', '2:3']);
      expect(ayahs.first.words, ['w1.5']);
      expect(ayahs.first.end, '(5)');
      expect(ayahs.first.translations, {'en.arberry': 'pick 1:5'});
      final none = await source.ayahs(ds.first.unit(1)!, const []);
      expect(none.length, 7);
      expect(none.every((a) => a.translations.isEmpty), isTrue);
      expect(await source.firstAyahOfPage(3), 12); // Madinah page 3 starts at 2:6
      expect(await source.firstAyahOfPage(3, MushafEdition.indopak), 10); // IndoPak page 3 starts at 2:4
      expect([for (final t in await source.translations()) t.id], ['en.arberry', 'en.sahih', 'ur.x']);
    });

    test('the basmala: 1:1 in the chosen script, with its translations; none before surahs 1 and 9', () async {
      final b = await source.basmala(['en.sahih']);
      expect(b.key, '1:1');
      expect(b.words, ['w1.1']);
      expect(b.translations, {'en.sahih': 'sahih 1:1'});
      expect((await source.basmala(const [], MushafEdition.indopak)).words, ['i1.1']);
      expect(
        [
          for (final s in [1, 2, 8, 9, 10, 114]) basmalaBefore(s),
        ],
        [false, true, true, false, true, true],
      );
    });

    test("ayahs in the IndoPak script: the same ayahs, each word's IndoPak text", () async {
      final ds = await source.divisions();
      final ayahs = await source.ayahs(ds[1].unit(2)!, ['en.arberry'], MushafEdition.indopak);
      expect([for (final a in ayahs) a.key], ['1:5', '1:6', '1:7', '2:1', '2:2', '2:3']);
      expect(ayahs.first.words, ['i1.5']);
      expect((ayahs.first.end, ayahs.first.edition), ('e5', MushafEdition.indopak));
      expect(ayahs.first.translations, {'en.arberry': 'pick 1:5'});
      expect((await source.ayahs(ds[1].unit(2)!, const [])).first.edition, MushafEdition.madinah);
    });
  });

  group('contextual view', () {
    late List<DivisionUnit> seen;
    late List<(int, int)> verses;
    int? verseReturns;
    Future<int?>? verseWaits; // the verse view stays open until this ends

    Future<Division> pumpView(
      WidgetTester tester, {
      int unit = 2,
      int? ayah,
      ContextualBar? bar,
      List<String>? translations,
      MushafEdition? edition,
    }) async {
      seen = [];
      verses = [];
      final division = (await source.divisions()).first;
      tester.view.physicalSize = const Size(500, 1600);
      tester.view.devicePixelRatio = 1;
      addTearDown(tester.view.reset);
      await tester.pumpWidget(
        SettingsScope(
          settings: settings,
          child: MaterialApp(
            theme: themeFor(Palette.light, Brightness.light),
            builder: (context, child) => Directionality(textDirection: TextDirection.rtl, child: child!),
            home: ContextualScreen(
              source: source,
              division: division,
              unit: unit,
              ayah: ayah,
              bar: bar,
              translations: translations,
              edition: edition,
              onUnit: seen.add,
              openVerse: (context, s, a, d) async {
                verses.add((s, a));
                return verseWaits ?? verseReturns;
              },
            ),
          ),
        ),
      );
      await tester.pumpAndSettle();
      return division;
    }

    Future<void> tapKey(WidgetTester tester, String key) async {
      await tester.ensureVisible(find.byKey(ValueKey(key)));
      await tester.pumpAndSettle();
      await tester.tap(find.byKey(ValueKey(key)));
    }

    Color? colourOf(WidgetTester tester, String ayah) => tester
        .widget<Material>(
          find.ancestor(of: find.byKey(ValueKey('cx_ayah_$ayah')), matching: find.byType(Material)).first,
        )
        .color;
    String title(WidgetTester tester) => tester.widget<Text>(find.byKey(const ValueKey('cx_title'))).data!;

    testWidgets('one ruku: each ayah with the default translation', (tester) async {
      await pumpView(tester);
      expect(title(tester), 'Ruku 2 · Second 1–5');
      expect(tester.widget<Text>(find.byKey(const ValueKey('cx_title'))).style, isNull, reason: "the bars' own style");
      expect(tester.widget<Text>(find.byKey(const ValueKey('cx_juz'))).data, 'Juz 1');
      expect(find.text('Ruku 2/3 in Quran  ·  1/2 in surah'), findsOneWidget);
      for (var a = 1; a <= 5; a++) {
        expect(find.byKey(ValueKey('cx_ayah_2:$a')), findsOneWidget);
        expect(find.text('$a. sahih 2:$a'), findsOneWidget);
      }
      expect(find.byKey(const ValueKey('cx_ayah_2:6')), findsNothing);
      expect(find.textContaining('pick'), findsNothing);
      expect(seen.single.key, 'ruku:2');
    });

    TextStyle arabicStyle(WidgetTester tester, String key) => tester
        .widget<RichText>(find.descendant(of: find.byKey(ValueKey('cx_arabic_$key')), matching: find.byType(RichText)))
        .text
        .style!;

    testWidgets("the basmala and its translation stand before a surah's first ayah", (tester) async {
      settings.contextTranslations = const ['en.sahih', 'en.arberry'];
      await pumpView(tester); // ruku 2: al-Baqarah 1-5
      final basmala = find.byKey(const ValueKey('cx_basmala_2'));
      expect(basmala, findsOneWidget);
      expect(find.descendant(of: basmala, matching: find.text('w1.1')), findsOneWidget);
      // Its translations, without an ayah number: it is not an ayah of this surah.
      expect(find.descendant(of: basmala, matching: find.text('sahih 1:1')), findsOneWidget);
      expect(find.descendant(of: basmala, matching: find.text('pick 1:1')), findsOneWidget);
      // Above the surah's first ayah.
      expect(
        tester.getBottomLeft(basmala).dy,
        lessThanOrEqualTo(tester.getTopLeft(find.byKey(const ValueKey('cx_ayah_2:1'))).dy),
      );
      // Arabic only: the basmala alone.
      settings.contextTranslations = const [];
      await tester.pumpAndSettle();
      expect(
        find.descendant(of: find.byKey(const ValueKey('cx_basmala_2')), matching: find.text('w1.1')),
        findsOneWidget,
      );
      expect(find.textContaining('1:1'), findsNothing);
    });

    testWidgets("no basmala before al-Fatiha (its first ayah is the basmala) or inside a surah", (tester) async {
      await pumpView(tester, unit: 1);
      expect(find.byKey(const ValueKey('cx_basmala_1')), findsNothing);
      expect(find.byKey(const ValueKey('cx_ayah_1:1')), findsOneWidget);
      await pumpView(tester, unit: 3); // al-Baqarah 6-10
      expect(
        find.byWidgetPredicate((w) => w.key is ValueKey && '${(w.key! as ValueKey).value}'.startsWith('cx_basmala')),
        findsNothing,
      );
    });

    testWidgets("the basmala in the IndoPak script when IndoPak is chosen", (tester) async {
      settings.mushaf = MushafEdition.indopak;
      await pumpView(tester);
      expect(
        find.descendant(of: find.byKey(const ValueKey('cx_basmala_2')), matching: find.text('i1.1')),
        findsOneWidget,
      );
    });

    testWidgets("the Arabic follows Settings' mushaf; a caller's mushaf overrides it", (tester) async {
      // Found by the user: with IndoPak chosen, the ruku view still showed the Madinah script.
      settings.mushaf = MushafEdition.indopak;
      await pumpView(tester);
      expect(find.textContaining('i2.1', findRichText: true), findsOneWidget);
      expect(find.textContaining('w2.1', findRichText: true), findsNothing);
      final style = arabicStyle(tester, '2:1');
      // Any letter spacing would turn off the IndoPak font's circles around ayah numbers.
      expect((style.fontFamily, style.letterSpacing), ('IndoPak', 0));
      // Larger than the Settings size, with closer lines (the user asked, 2026-12-14).
      expect((style.fontSize, style.height), (settings.arabicSize * indoPakScale, indoPakLineHeight));

      await pumpView(tester, edition: MushafEdition.madinah);
      expect(find.textContaining('w2.1', findRichText: true), findsOneWidget);
      expect(arabicStyle(tester, '2:1').fontFamily, 'Hafs');
      expect(settings.mushaf, MushafEdition.indopak, reason: 'a caller never writes Settings');
    });

    testWidgets('no translation, or several in list order with their names', (tester) async {
      settings.contextTranslations = const [];
      await pumpView(tester);
      expect(find.textContaining('sahih'), findsNothing);
      expect(find.byKey(const ValueKey('cx_ayah_2:1')), findsOneWidget);
      settings.contextTranslations = const ['en.arberry', 'ur.x'];
      await tester.pumpAndSettle();
      expect(find.text('1. pick 2:1'), findsOneWidget);
      expect(find.text('urdu 2:1'), findsOneWidget);
      // Five ayahs and the basmala before al-Baqarah.
      expect(find.text('Pickthall'), findsNWidgets(6));
      expect(find.text('Urdu one'), findsNWidgets(6));
    });

    testWidgets("a caller's translations (a study plan's) override Settings without changing them", (tester) async {
      await pumpView(tester, translations: const ['ur.x', 'en.arberry']);
      expect(find.text('urdu 2:1'), findsOneWidget);
      expect(find.text('1. pick 2:1'), findsOneWidget);
      expect(find.textContaining('sahih'), findsNothing);
      // Urdu first, as the caller ordered them.
      expect(tester.getTopLeft(find.text('urdu 2:1')).dy, lessThan(tester.getTopLeft(find.text('1. pick 2:1')).dy));
      expect(settings.contextTranslations, ['en.sahih']);
      // A change in Settings does not reach this view.
      settings.contextTranslations = const [];
      await tester.pumpAndSettle();
      expect(find.text('urdu 2:1'), findsOneWidget);
    });

    testWidgets('Arabic only for one caller', (tester) async {
      await pumpView(tester, translations: const []);
      expect(find.textContaining('sahih'), findsNothing);
      expect(find.byKey(const ValueKey('cx_ayah_2:1')), findsOneWidget);
    });

    testWidgets('swipe and buttons move between rukus', (tester) async {
      await pumpView(tester);
      // RTL: the next ruku comes in from the left, so the finger moves right.
      await tester.fling(find.byKey(const ValueKey('cx_units')), const Offset(400, 0), 1000);
      await tester.pumpAndSettle();
      expect(title(tester), 'Ruku 3 · Second 6–10');
      expect(find.byKey(const ValueKey('cx_next')), findsNothing); // the last ruku
      await tapKey(tester, 'cx_prev');
      await tester.pumpAndSettle();
      expect(title(tester), 'Ruku 2 · Second 1–5');
      await tapKey(tester, 'cx_prev');
      await tester.pumpAndSettle();
      expect(title(tester), 'Ruku 1 · First 1–7');
      expect(find.byKey(const ValueKey('cx_prev')), findsNothing); // the first ruku
      await tapKey(tester, 'cx_next');
      await tester.pumpAndSettle();
      expect([for (final u in seen) u.seq], [2, 3, 2, 1, 2]);
    });

    testWidgets('tapping an ayah opens the verse view; back, the view follows to where the reader got', (tester) async {
      verseReturns = 13; // the reader swiped on to 2:7, in ruku 3
      await pumpView(tester);
      await tester.tap(find.byKey(const ValueKey('cx_ayah_2:3')));
      await tester.pumpAndSettle();
      expect(verses, [(2, 3)]);
      expect(title(tester), 'Ruku 3 · Second 6–10');
      expect(colourOf(tester, '2:7'), Colors.transparent, reason: 'the colour is only of a verse being opened');
      await tapKey(tester, 'cx_prev');
      await tester.pumpAndSettle();
      expect(colourOf(tester, '2:3'), Colors.transparent);
      verseReturns = null;
    });

    testWidgets('an ayah opened from search has its colour until the first touch; a plan keeps it', (tester) async {
      for (final plan in [false, true]) {
        await tester.pumpWidget(const SizedBox());
        await pumpView(tester, ayah: 9, bar: plan ? (context, u) => const Text('bar') : null);
        expect(colourOf(tester, '2:3'), isNot(Colors.transparent));
        final finger = await tester.startGesture(tester.getCenter(find.byKey(const ValueKey('cx_scroll'))));
        await finger.moveBy(const Offset(0, -30));
        await tester.pump();
        expect(colourOf(tester, '2:3') == Colors.transparent, !plan);
        await finger.cancel();
        await tester.pumpAndSettle();
      }
    });

    testWidgets('the tapped ayah has a colour until the reader is back, also when the verse view names none', (
      tester,
    ) async {
      final back = Completer<int?>();
      verseWaits = back.future;
      await pumpView(tester);
      await tester.tap(find.byKey(const ValueKey('cx_ayah_2:3')));
      await tester.pumpAndSettle();
      expect(colourOf(tester, '2:3'), isNot(Colors.transparent));
      back.complete(null);
      await tester.pumpAndSettle();
      expect(colourOf(tester, '2:3'), Colors.transparent);
      verseWaits = null;
    });

    testWidgets('openContextual-style bar is built for the unit on screen', (tester) async {
      await pumpView(tester, bar: (context, u) => Text('bar ${u.key}', textDirection: TextDirection.ltr));
      expect(find.text('bar ruku:2'), findsOneWidget);
      await tapKey(tester, 'cx_next');
      await tester.pumpAndSettle();
      expect(find.text('bar ruku:3'), findsOneWidget);
    });
  });

  group('unit band in the verse view', () {
    Future<void> pumpBand(WidgetTester tester, Division d, int ayah, {int opened = 2}) => tester.pumpWidget(
      MaterialApp(
        theme: themeFor(Palette.light, Brightness.light),
        home: Scaffold(
          body: UnitBand(division: d, index: source.index, ayah: ayah, opened: d.unit(opened)!),
        ),
      ),
    );
    String note(WidgetTester tester) => tester.widget<Text>(find.byKey(const ValueKey('unit_band_note'))).data!;
    String unit(WidgetTester tester) => tester.widget<Text>(find.byKey(const ValueKey('unit_band_unit'))).data!;

    testWidgets('place in the unit, its last ayah, and where the next begins', (tester) async {
      final d = (await tester.runAsync(source.divisions))!.first;
      await pumpBand(tester, d, 9); // 2:3
      expect(unit(tester), 'Ruku 2 · 2:1–5');
      expect(note(tester), 'Ayah 3 of 5');
      await pumpBand(tester, d, 11); // 2:5
      expect(note(tester), 'Last ayah · next: Ruku 3');
      await pumpBand(tester, d, 12); // 2:6, swiped on into ruku 3
      expect(unit(tester), 'Ruku 3 · 2:6–10');
      expect(note(tester), 'Ruku 3 begins');
      await pumpBand(tester, d, 7); // 2:1, the opened ruku's own first ayah
      expect(note(tester), 'Ayah 1 of 5');
      await pumpBand(tester, d, 16); // the very last ayah: no next unit
      expect(note(tester), 'Ayah 5 of 5');
    });
  });

  group('settings', () {
    Future<void> pumpControls(WidgetTester tester) async {
      tester.view.physicalSize = const Size(500, 1600);
      tester.view.devicePixelRatio = 1;
      addTearDown(tester.view.reset);
      await tester.pumpWidget(
        MaterialApp(
          theme: themeFor(Palette.light, Brightness.light),
          home: SettingsScope(
            settings: settings,
            child: Scaffold(
              body: ListView(
                children: [
                  const ReadingViewControl(),
                  DivisionControl(source: source),
                  ContextTranslationsControl(source: source),
                ],
              ),
            ),
          ),
        ),
      );
      await tester.pumpAndSettle();
    }

    test('Continue reading: the last ruku in the Contextual view, else the last page in the chosen view', () {
      final unit = continueTarget(ReadingView.contextual, unitKey: 'ruku:35', unitLabel: 'Ruku 35 · x', page: 42);
      expect((unit as ContinueUnit).key, 'ruku:35');
      expect(unit.label, 'Ruku 35 · x');
      // No ruku read yet: the last page, which openContinue opens in the chosen
      // view (the ruku of its first ayah), not always the mushaf.
      final page = continueTarget(ReadingView.contextual, page: 42);
      expect((page as ContinuePage).page, 42);
      expect(page.label, 'page 42');
      expect(continueTarget(ReadingView.page, unitKey: 'ruku:35', unitLabel: 'R', page: 42), isA<ContinuePage>());
      expect(continueTarget(ReadingView.contextual), isNull);
    });

    test('defaults, then values are kept', () async {
      expect(settings.readingView, ReadingView.page);
      expect(settings.contextTranslations, ['en.sahih']);
      expect(settings.divisionId, 'ruku');
      settings.readingView = ReadingView.contextual;
      settings.contextTranslations = const [];
      settings.divisionId = 'other';
      final again = await Settings.load();
      expect(again.readingView, ReadingView.contextual);
      expect(again.contextTranslations, isEmpty);
      expect(again.divisionId, 'other');
    });

    testWidgets('reading view, division and translations', (tester) async {
      await pumpControls(tester);
      await tester.tap(find.text('Contextual'));
      await tester.pumpAndSettle();
      expect(settings.readingView, ReadingView.contextual);
      // Two divisions in this database, so the choice is shown.
      await tester.tap(find.byKey(const ValueKey('division_other')));
      await tester.pumpAndSettle();
      expect(settings.divisionId, 'other');
      // Translations: open the list, add one (it goes last: the reader orders them), then clear all.
      await tester.tap(find.byKey(const ValueKey('context_tr_list')));
      await tester.pumpAndSettle();
      await tester.tap(find.byKey(const ValueKey('context_tr_en.arberry')));
      await tester.pumpAndSettle();
      expect(settings.contextTranslations, ['en.sahih', 'en.arberry']);
      await tester.tap(find.byKey(const ValueKey('context_tr_en.arberry')));
      await tester.pumpAndSettle();
      await tester.tap(find.byKey(const ValueKey('context_tr_en.sahih')));
      await tester.pumpAndSettle();
      expect(settings.contextTranslations, isEmpty);
      expect(find.text('None: the Arabic alone.'), findsOneWidget);
    });

    testWidgets('the division choice is hidden while there is only one', (tester) async {
      await db.delete('division_unit', where: "division_id = 'other'");
      source = SqlContextSource(db, surahs);
      await pumpControls(tester);
      expect(find.byKey(const ValueKey('division_ruku')), findsNothing);
    });
  });

  // The real content database, if app_bundle.py has built it.
  const asset = 'assets/content.sqlite';
  test('real data: 556 rukus; 2:255 is in ruku 35 (2:254-257)', () async {
    final real = await databaseFactoryFfiNoIsolate.openDatabase(
      File(asset).absolute.path,
      options: OpenDatabaseOptions(readOnly: true),
    );
    addTearDown(real.close);
    final surahRows = await real.rawQuery('SELECT surah_no, ayah_count FROM surah ORDER BY surah_no');
    final ss = [for (final r in surahRows) Surah(r['surah_no'] as int, r['ayah_count'] as int, true, 1, '', '', '')];
    final src = SqlContextSource(real, ss);
    final ruku = (await src.divisions()).firstWhere((d) => d.id == 'ruku');
    expect(ruku.units.length, 556);
    final u = ruku.unitAt(src.index.of(2, 255));
    expect((u.key, src.index.at(u.first), src.index.at(u.last)), ('ruku:35', (2, 254), (2, 257)));
    final ayahs = await src.ayahs(u, ['en.sahih', 'ur.maududi']);
    expect(ayahs.length, 4);
    expect(ayahs.every((a) => a.words.isNotEmpty && a.end.isNotEmpty && a.translations.length == 2), isTrue);
  }, skip: File(asset).existsSync() ? null : 'run app_bundle.py first: $asset is missing');
}
