import 'package:flutter/gestures.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:mushaf_study/src/content.dart';
import 'package:mushaf_study/src/mushaf.dart';
import 'package:mushaf_study/src/mushaf_choice/chooser.dart';
import 'package:mushaf_study/src/mushaf_choice/edition.dart';
import 'package:mushaf_study/src/settings.dart';
import 'package:mushaf_study/src/surah_list.dart';
import 'package:mushaf_study/src/verse.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:sqflite_common_ffi/sqflite_ffi.dart';

const surahs = [Surah(1, 2, true, 1, 'A', 'First', 'The first'), Surah(2, 1, false, 1, 'B', 'Second', 'The second')];

/// Surah 1 (two ayahs of one word) and surah 2 (one ayah of two words), with
/// their ayah-end markers. Madinah: everything on page 1. IndoPak: surah 1 on
/// page 1, surah 2 on page 2 under its header and basmala.
Future<Database> makeDb() async {
  final db = await databaseFactoryFfiNoIsolate.openDatabase(inMemoryDatabasePath);
  await db.execute('CREATE TABLE surah (surah_no INTEGER PRIMARY KEY)');
  await db.execute(
    'CREATE TABLE word (word_id INTEGER PRIMARY KEY, surah_no INT, ayah_no INT, word_position INT, kind TEXT)',
  );
  await db.execute('CREATE TABLE ayah (surah_no INT, ayah_no INT)');
  await db.execute(
    'CREATE TABLE mushaf_word (mushaf_id TEXT, word_id INT, page INT, line INT, text TEXT, glyph TEXT, '
    'PRIMARY KEY (mushaf_id, word_id))',
  );
  await db.execute(
    'CREATE TABLE mushaf_line (mushaf_id TEXT, page INT, line INT, line_type TEXT, is_centered INT, surah_no INT, '
    'first_word_id INT, last_word_id INT)',
  );
  await db.execute('CREATE TABLE division (division_id TEXT, name TEXT, mushaf_id TEXT, source TEXT, sort INT)');
  await db.execute(
    'CREATE TABLE division_unit (division_id TEXT, seq INT, first_surah_no INT, first_ayah_no INT, '
    'last_surah_no INT, last_ayah_no INT, PRIMARY KEY (division_id, seq))',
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
  final b = db.batch();
  var id = 0;
  void word(int s, int a, int pos, String kind, int madinahLine, int ipPage, int ipLine) {
    id++;
    final key = '$s:$a:$pos';
    b.insert('word', {'word_id': id, 'surah_no': s, 'ayah_no': a, 'word_position': pos, 'kind': kind});
    b.insert('mushaf_word', {
      'mushaf_id': 'madinah',
      'word_id': id,
      'page': 1,
      'line': madinahLine,
      'text': 'h$key',
      'glyph': 'g$key',
    });
    b.insert('mushaf_word', {'mushaf_id': 'indopak', 'word_id': id, 'page': ipPage, 'line': ipLine, 'text': 'i$key'});
  }

  word(1, 1, 1, 'word', 2, 1, 2);
  word(1, 1, 2, 'ayah_end', 2, 1, 2);
  word(1, 2, 1, 'word', 3, 1, 3);
  word(1, 2, 2, 'ayah_end', 3, 1, 3);
  word(2, 1, 1, 'word', 6, 2, 3);
  word(2, 1, 2, 'word', 6, 2, 3);
  word(2, 1, 3, 'ayah_end', 6, 2, 3);
  for (final s in [1, 2]) {
    b.insert('surah', {'surah_no': s});
  }
  for (final (s, a) in [(1, 1), (1, 2), (2, 1)]) {
    b.insert('ayah', {'surah_no': s, 'ayah_no': a});
  }
  for (final (p, l, t, s, f, la) in [
    (1, 1, 'surah_name', 1, null, null),
    (1, 2, 'ayah', null, 1, 2),
    (1, 3, 'ayah', null, 3, 4),
    (1, 4, 'surah_name', 2, null, null),
    (1, 5, 'basmallah', null, null, null),
    (1, 6, 'ayah', null, 5, 7),
  ]) {
    b.insert('mushaf_line', {
      'mushaf_id': 'madinah',
      'page': p,
      'line': l,
      'line_type': t,
      'is_centered': 0,
      'surah_no': s,
      'first_word_id': f,
      'last_word_id': la,
    });
  }
  for (final (p, l, t, s) in [
    (1, 1, 'surah_name', 1),
    (1, 2, 'ayah', null),
    (1, 3, 'ayah', null),
    (2, 1, 'surah_name', 2),
    (2, 2, 'basmallah', null),
    (2, 3, 'ayah', null),
  ]) {
    b.insert('mushaf_line', {
      'mushaf_id': 'indopak',
      'page': p,
      'line': l,
      'line_type': t,
      'is_centered': t == 'ayah' ? 0 : 1,
      'surah_no': s,
    });
  }
  // Each mushaf has its own juz: all three ayahs are juz 1 in Madinah; IndoPak's para 2 starts at 2:1.
  b.insert('division', {'division_id': 'ruku', 'name': 'ruku', 'source': 't', 'sort': 0});
  b.insert('division', {'division_id': 'madinah_juz', 'name': 'juz', 'mushaf_id': 'madinah', 'source': 't', 'sort': 1});
  b.insert('division', {'division_id': 'indopak_juz', 'name': 'juz', 'mushaf_id': 'indopak', 'source': 't', 'sort': 1});
  for (final (d, seq, s1, a1, s2, a2) in [
    ('ruku', 1, 1, 1, 2, 1),
    ('madinah_juz', 1, 1, 1, 2, 1),
    ('indopak_juz', 1, 1, 1, 1, 2),
    ('indopak_juz', 2, 2, 1, 2, 1),
  ]) {
    b.insert('division_unit', {
      'division_id': d,
      'seq': seq,
      'first_surah_no': s1,
      'first_ayah_no': a1,
      'last_surah_no': s2,
      'last_ayah_no': a2,
    });
  }
  await b.commit(noResult: true);
  return db;
}

Future<Widget> app(Settings settings, Widget child) async => SettingsScope(
  settings: settings,
  child: MaterialApp(theme: themeFor(Palette.light, Brightness.light), home: child),
);

void main() {
  group('region default', () {
    test('IndoPak regions and languages; Madinah elsewhere', () {
      expect(regionDefault(const [Locale('en', 'PK')]), MushafEdition.indopak);
      expect(regionDefault(const [Locale('hi', 'IN')]), MushafEdition.indopak);
      expect(regionDefault(const [Locale('bn', 'BD')]), MushafEdition.indopak);
      expect(regionDefault(const [Locale('en', 'za')]), MushafEdition.indopak);
      expect(regionDefault(const [Locale('ur', 'GB')]), MushafEdition.indopak, reason: 'Urdu in any region');
      expect(regionDefault(const [Locale('en', 'GB'), Locale('ur')]), MushafEdition.indopak);
      expect(regionDefault(const [Locale('en', 'GB')]), MushafEdition.madinah);
      expect(regionDefault(const [Locale('ar', 'SA')]), MushafEdition.madinah);
      expect(regionDefault(const [Locale('en')]), MushafEdition.madinah);
      expect(regionDefault(const []), MushafEdition.madinah);
    });
  });

  group('choice and setting', () {
    late Database db;
    late Settings settings;
    late Content content;

    setUp(() async {
      SharedPreferences.setMockInitialValues({});
      settings = await Settings.load();
      db = await makeDb();
      content = await Content.forTest(db, await SharedPreferences.getInstance(), surahs);
    });
    tearDown(() => db.close());

    test('not chosen until saved; the choice persists', () async {
      expect(settings.mushafChoice, isNull);
      expect(settings.mushaf, MushafEdition.madinah);
      settings.mushaf = MushafEdition.indopak;
      final again = await Settings.load();
      expect(again.mushafChoice, MushafEdition.indopak);
      expect(content.edition, MushafEdition.indopak, reason: 'Content reads the same preference');
    });

    testWidgets('first launch: the suggestion is preselected; Continue saves the choice', (tester) async {
      var chosen = 0;
      await tester.pumpWidget(
        await app(
          settings,
          MushafChoiceScreen(content: content, suggested: MushafEdition.indopak, onChosen: () => chosen++),
        ),
      );
      await tester.pumpAndSettle();
      expect(find.text('Suggested for your region'), findsOneWidget);
      expect(find.byIcon(Icons.radio_button_checked), findsOneWidget);
      final preview = tester.widget<Text>(find.byKey(const ValueKey('mushaf_preview_indopak')));
      expect(preview.data, 'i1:1:1');
      expect(preview.style!.fontFamily, 'IndoPak');
      expect(tester.widget<Text>(find.byKey(const ValueKey('mushaf_preview_madinah'))).data, 'h1:1:1');

      await tester.tap(find.byKey(const ValueKey('mushaf_continue')));
      expect(settings.mushafChoice, MushafEdition.indopak);
      expect(chosen, 1);
    });

    testWidgets('first launch: the reader can pick the other mushaf', (tester) async {
      await tester.pumpWidget(
        await app(settings, MushafChoiceScreen(content: content, suggested: MushafEdition.indopak, onChosen: () {})),
      );
      await tester.tap(find.byKey(const ValueKey('mushaf_madinah')));
      await tester.pump();
      await tester.tap(find.byKey(const ValueKey('mushaf_continue')));
      expect(settings.mushafChoice, MushafEdition.madinah);
    });

    testWidgets('Settings row changes the mushaf', (tester) async {
      settings.mushaf = MushafEdition.madinah;
      await tester.pumpWidget(await app(settings, const SettingsScreen()));
      expect(find.text('Mushaf'), findsOneWidget);
      await tester.tap(find.text('IndoPak'));
      await tester.pump();
      expect(settings.mushaf, MushafEdition.indopak);
      expect(find.text(MushafEdition.indopak.description), findsOneWidget);
    });
  });

  group('content follows the chosen mushaf', () {
    late Database db;
    late Content content;
    late Settings settings;

    setUp(() async {
      SharedPreferences.setMockInitialValues({});
      settings = await Settings.load();
      db = await makeDb();
      content = await Content.forTest(db, await SharedPreferences.getInstance(), surahs);
    });
    tearDown(() => db.close());

    test('pages, page of an ayah, surah start page and last page', () async {
      settings.mushaf = MushafEdition.madinah;
      final m = await content.page(1);
      expect(m.edition, MushafEdition.madinah);
      expect([for (final l in m.lines) l.type], ['surah_name', 'ayah', 'ayah', 'surah_name', 'basmallah', 'ayah']);
      expect(m.lines[5].words.map((w) => w.glyph), ['g2:1:1', 'g2:1:2', 'g2:1:3']);
      expect(await content.pageOfAyah(2, 1), 1);
      expect(content.startPage(surahs[1]), 1);
      content.saveLastPage(1);

      settings.mushaf = MushafEdition.indopak;
      expect(content.cachedPage(1), isNull, reason: 'each mushaf has its own page cache');
      final p2 = await content.page(2);
      expect(p2.edition, MushafEdition.indopak);
      expect([for (final l in p2.lines) l.type], ['surah_name', 'basmallah', 'ayah']);
      expect(
        [for (final w in p2.lines[2].words) (w.key, w.glyph, w.isEnd)],
        [('2:1:1', 'i2:1:1', false), ('2:1:2', 'i2:1:2', false), ('2:1:3', 'i2:1:3', true)],
      );
      expect((p2.juz, p2.surah), (2, 2));
      expect(await content.pageOfAyah(2, 1), 2);
      expect(await content.pageOfAyah(9, 9), 0);
      expect(content.startPage(surahs[1]), 2);
      expect(content.indopakBasmala, ['i1:1:1']);
      expect(content.lastPage, isNull, reason: 'the IndoPak mushaf keeps its own last page');
      content.saveLastPage(2);
      settings.mushaf = MushafEdition.madinah;
      expect(content.lastPage, 1);
    });

    test('a caller can ask for either mushaf, whatever the setting', () async {
      settings.mushaf = MushafEdition.madinah;
      final ip = await content.page(2, MushafEdition.indopak);
      expect(ip.edition, MushafEdition.indopak);
      expect(content.cachedPage(2), isNull, reason: 'the setting still says Madinah');
      expect(content.cachedPage(2, MushafEdition.indopak), same(ip));
      expect(await content.pageOfAyah(2, 1, MushafEdition.indopak), 2);
      expect(content.startPage(surahs[1], MushafEdition.indopak), 2);
      content.saveLastPage(2, MushafEdition.indopak);
      expect(content.lastPage, isNull, reason: 'the Madinah last page is untouched');
      expect(settings.mushaf, MushafEdition.madinah, reason: 'nothing is written back to the setting');
      expect(MushafEdition.fromName('indopak'), MushafEdition.indopak);
      expect([for (final e in MushafEdition.values) e.name], ['madinah', 'indopak'], reason: 'stable ids plans store');
    });

    testWidgets('a page passed its own mushaf draws it, whatever the setting', (tester) async {
      settings.mushaf = MushafEdition.madinah;
      await tester.runAsync(() => content.page(2, MushafEdition.indopak));
      await tester.pumpWidget(
        await app(
          settings,
          Scaffold(
            body: MushafPageView(
              content: content,
              page: 2,
              edition: MushafEdition.indopak,
              selected: ValueNotifier(null),
              onTap: (_) {},
            ),
          ),
        ),
      );
      await tester.pump();
      final rich = tester.widget<RichText>(
        find.descendant(of: find.byKey(const ValueKey('line_2_3')), matching: find.byType(RichText)),
      );
      expect(rich.text.style!.fontFamily, 'IndoPak');
    });

    testWidgets('the surah list opens an IndoPak page past 604', (tester) async {
      // Bug found on the phone: the list ignored pages above 604, so surahs 110-114 (IndoPak 609-610) did not open.
      await tester.runAsync(() async {
        await db.update('mushaf_line', {'page': 610}, where: "mushaf_id = 'indopak' AND page = 2");
        await db.update('mushaf_word', {'page': 610}, where: "mushaf_id = 'indopak' AND page = 2");
        content = await Content.forTest(db, await SharedPreferences.getInstance(), surahs);
      });
      settings.mushaf = MushafEdition.indopak;
      settings.readingView = ReadingView.page;
      await tester.pumpWidget(await app(settings, SurahListScreen(content: content)));
      await tester.tap(find.byKey(const ValueKey('surah_2')));
      await tester.pump();
      await tester.pump(const Duration(milliseconds: 300));
      expect(tester.widget<MushafScreen>(find.byType(MushafScreen)).page, 610);
    });

    testWidgets('an IndoPak page: header, basmala and tappable words in the IndoPak font', (tester) async {
      settings.mushaf = MushafEdition.indopak;
      await tester.runAsync(() => content.page(2));
      final tapped = <String>[];
      await tester.pumpWidget(
        await app(
          settings,
          Scaffold(
            // A theme's letter spacing must not reach the page: found on the phone, it turned off the font's
            // circles around ayah numbers and pushed lines past the page edge.
            body: DefaultTextStyle.merge(
              style: const TextStyle(letterSpacing: 0.25),
              child: MushafPageView(
                content: content,
                page: 2,
                selected: ValueNotifier(null),
                onTap: (w) => tapped.add(w.key),
              ),
            ),
          ),
        ),
      );
      await tester.pump();
      expect(find.byKey(const ValueKey('line_2_1')), findsOneWidget);
      expect(find.byKey(const ValueKey('line_2_3')), findsOneWidget);
      final rich = tester.widget<RichText>(
        find.descendant(of: find.byKey(const ValueKey('line_2_3')), matching: find.byType(RichText)),
      );
      expect(rich.text.style!.fontFamily, 'IndoPak');
      expect(rich.text.style!.letterSpacing, 0);
      final words = <WordSpan>[];
      rich.text.visitChildren((s) {
        if (s is WordSpan) words.add(s);
        return true;
      });
      expect(
        [for (final w in words) (w.wordKey, w.text)],
        [('2:1:1', 'i2:1:1'), ('2:1:2', 'i2:1:2'), ('2:1:3', 'i2:1:3')],
      );
      (words[1].recognizer! as TapGestureRecognizer).onTap!();
      expect(tapped, ['2:1:2']);
      final basmala = tester.widget<Text>(
        find.descendant(of: find.byKey(const ValueKey('line_2_2')), matching: find.byType(Text)),
      );
      expect((basmala.data, basmala.style!.fontFamily), ('i1:1:1', 'IndoPak'));
    });

    testWidgets(
      "the page's own words are English, in the bar only: the surah, juz and page; the lines keep off the bar",
      (tester) async {
        settings.mushaf = MushafEdition.indopak;
        await tester.runAsync(() => content.page(2));
        await tester.pumpWidget(await app(settings, MushafScreen(content: content, page: 2)));
        await tester.pump();
        expect(tester.widget<Text>(find.byKey(const ValueKey('mushaf_place'))).data, 'Juz 2 \u00B7 Page 2');
        expect(find.text('2'), findsNothing, reason: 'the number is not repeated under the page');
        final body = tester.getRect(find.byKey(const ValueKey('ready_2')));
        expect(body.top - tester.getRect(find.byType(AppBar)).bottom, pageMargin.top);
        final bar = tester.widgetList<Text>(find.descendant(of: find.byType(AppBar), matching: find.byType(Text)));
        expect([for (final t in bar) t.data], hasLength(2));
        expect([for (final t in bar) t.data!].join(), isNot(matches(RegExp('[\u0600-\u06FF]'))));
      },
    );

    testWidgets('a tapped ayah is coloured with the spaces between its words, until the reader is back', (
      tester,
    ) async {
      settings.mushaf = MushafEdition.indopak;
      await tester.runAsync(() => content.page(2));
      await tester.pumpWidget(await app(settings, MushafScreen(content: content, page: 2, ayah: '2:1')));
      await tester.pump();
      List<(String, bool)> spans() {
        final rich = tester.widget<RichText>(
          find.descendant(
            of: find.byKey(const ValueKey('line_2_3'), skipOffstage: false),
            matching: find.byType(RichText, skipOffstage: false),
          ),
        );
        final out = <(String, bool)>[];
        rich.text.visitChildren((s) {
          final t = s as TextSpan;
          if (t.text != null) out.add((t.text!, t.style?.backgroundColor != null));
          return true;
        });
        return out;
      }

      expect([for (final (_, coloured) in spans()) coloured], everyElement(isTrue), reason: 'opened from search');
      final finger = await tester.startGesture(const Offset(200, 500));
      await tester.pump();
      expect([for (final (_, coloured) in spans()) coloured], everyElement(isFalse), reason: 'gone at a touch');
      await finger.cancel();
      final page = tester.widget<MushafPageView>(find.byKey(const ValueKey('page_2')));
      page.onTap((await content.page(2)).lines[2].words.first);
      await tester.pump();
      expect(spans(), [('i2:1:1', true), (' ', true), ('i2:1:2', true), (' ', true), ('i2:1:3', true)]);
      await tester.runAsync(() => Future<void>.delayed(const Duration(milliseconds: 50)));
      await tester.pump(const Duration(seconds: 1));
      expect(find.byType(VerseScreen), findsOneWidget);
      await tester.pageBack();
      await tester.pump();
      await tester.pump(const Duration(seconds: 1));
      expect([for (final (_, coloured) in spans()) coloured], everyElement(isFalse));
    });

    test('a verse in each mushaf\'s script, with its page in that mushaf', () async {
      settings.mushaf = MushafEdition.madinah;
      final m = await content.verse(2, 1);
      expect((m.edition, m.page), (MushafEdition.madinah, 1));
      expect([for (final w in m.words) w.text], ['h2:1:1', 'h2:1:2', 'h2:1:3']);
      final i = await content.verse(2, 1, MushafEdition.indopak);
      expect((i.edition, i.page), (MushafEdition.indopak, 2));
      expect([for (final w in i.words) w.text], ['i2:1:1', 'i2:1:2', 'i2:1:3']);
      expect([for (final w in i.words) (w.key, w.isEnd)], [('2:1:1', false), ('2:1:2', false), ('2:1:3', true)]);
    });

    testWidgets('the verse screen shows the IndoPak script when IndoPak is chosen', (tester) async {
      // Found by the user: the verse screen stayed in the Madinah script.
      settings.mushaf = MushafEdition.indopak;
      await tester.pumpWidget(await app(settings, VerseScreen(content: content, surah: 2, ayah: 1)));
      await tester.runAsync(() => Future<void>.delayed(const Duration(milliseconds: 50)));
      await tester.pump();
      final word = tester.widget<Text>(find.text('i2:1:2'));
      expect((word.style!.fontFamily, word.style!.letterSpacing), ('IndoPak', 0));
      expect((word.style!.fontSize, word.style!.height), (settings.arabicSize * indoPakScale, indoPakLineHeight));
      expect(find.text('h2:1:2'), findsNothing);
    });

    testWidgets('a verse opened from a Madinah page stays in the Madinah script', (tester) async {
      settings.mushaf = MushafEdition.indopak;
      await tester.pumpWidget(
        await app(settings, VerseScreen(content: content, surah: 2, ayah: 1, edition: MushafEdition.madinah)),
      );
      await tester.runAsync(() => Future<void>.delayed(const Duration(milliseconds: 50)));
      await tester.pump();
      expect(tester.widget<Text>(find.text('h2:1:2')).style!.fontFamily, 'Hafs');
    });
  });
}
