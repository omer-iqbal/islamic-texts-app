import 'dart:io';

import 'package:flutter/rendering.dart' show MatrixUtils, RenderParagraph;
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:mushaf_study/src/content.dart';
import 'package:mushaf_study/src/contextual/contextual_screen.dart';
import 'package:mushaf_study/src/contextual/divisions.dart';
import 'package:mushaf_study/src/notes/editions.dart';
import 'package:mushaf_study/src/notes/note_text.dart' show TranslationText;
import 'package:mushaf_study/src/notes/print_pages.dart';
import 'package:mushaf_study/src/settings.dart';
import 'package:mushaf_study/src/verse.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:sqflite_common_ffi/sqflite_ffi.dart';

import 'mushaf_choice_test.dart' as base;

/// The small mushaf of mushaf_choice_test (1:1, 1:2, 2:1) with editions:
/// A1 has notes, A2 (the same author) points to A1's notes, A3 is a copy of
/// A1, B has none.
Future<Database> makeDb() async {
  final db = await base.makeDb();
  await db.execute('CREATE TABLE division_unit_name (division_id TEXT, seq INT, language TEXT, name TEXT)');
  final b = db.batch();
  for (final (id, name, author, notes, copyOf) in [
    ('en.a1', 'Noted', 'Author A', null, null),
    ('en.a2', 'Plain', 'Author A', 'en.a1', null),
    ('en.a3', 'Copy', 'Author A', null, 'en.a1'),
    ('en.b', 'Bee', 'Author B', null, null),
  ]) {
    b.insert('edition', {
      'edition_id': id,
      'kind': 'translation',
      'language': 'en',
      'direction': 'ltr',
      'notes_edition_id': notes,
      'duplicate_of': copyOf,
    });
    b.insert('edition_name', {'edition_id': id, 'language': 'en', 'name': name, 'author': author});
  }
  for (final (id, s, a, text) in [
    ('en.a1', 1, 1, 'one[^1] two.[^1-A]'),
    ('en.a1', 1, 2, 'three[^1]'),
    ('en.a1', 2, 1, 'four[^1]'),
    ('en.a2', 1, 1, 'uno'),
    ('en.a2', 1, 2, 'due[^1]'),
    ('en.a2', 2, 1, 'tre[^9]'),
    ('en.a3', 1, 1, 'copy'),
    ('en.b', 1, 1, 'bee 1:1'),
    ('en.b', 2, 1, 'bee 2:1'),
  ]) {
    b.insert('quran_translation_text', {'edition_id': id, 'surah_no': s, 'ayah_no': a, 'text': text});
  }
  // words 1-2 are 1:1, 3-4 are 1:2, 5-7 are 2:1
  for (final (seq, f, l, no, text) in [
    (1, 1, 2, '1', 'first *great* note\nits second paragraph'),
    (2, 3, 4, '1', 'note of 1:2'),
    (3, 5, 7, '1', 'note of 2:1'),
  ]) {
    b.insert('quran_commentary', {
      'edition_id': 'en.a1',
      'seq': seq,
      'first_word_id': f,
      'last_word_id': l,
      'note_no': no,
      'text': text,
    });
  }
  await b.commit(noResult: true);
  return db;
}

/// Where [word] is drawn: its box in the paragraph that has it.
Rect _wordBox(WidgetTester tester, String word) {
  for (final p in tester.renderObjectList<RenderParagraph>(find.byType(RichText))) {
    final at = p.text.toPlainText().indexOf(word);
    if (at < 0) continue;
    final box = p.getBoxesForSelection(TextSelection(baseOffset: at, extentOffset: at + word.length)).first.toRect();
    return MatrixUtils.transformRect(p.getTransformTo(null), box);
  }
  throw StateError('no $word');
}

void main() {
  late Database db;
  late Settings settings;
  late Content content;

  setUp(() async {
    SharedPreferences.setMockInitialValues({});
    settings = await Settings.load();
    db = await makeDb();
    content = await Content.forTest(db, await SharedPreferences.getInstance(), base.surahs);
  });
  tearDown(() => db.close());

  Finder marker(String edition, String ayah, String number) => find.byKey(ValueKey('note_${edition}_${ayah}_$number'));

  Future<void> pumpVerse(WidgetTester tester, int surah, int ayah) async {
    tester.view.physicalSize = const Size(500, 1400);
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
    await tester.pumpAndSettle();
  }

  group('data', () {
    test('a copy is not listed; an author with two editions is named with the edition', () async {
      expect(
        [for (final t in await content.translations()) (t.id, t.translator, t.hasNotes)],
        [('en.a1', 'Author A · Noted', true), ('en.a2', 'Author A · Plain', true), ('en.b', 'Author B', false)],
      );
    });

    test('a note: its own ayah first, then the surah, in the edition that has the notes', () async {
      expect((await loadNote(db, 'en.a1', 1, 1, '1'))!.text, startsWith('first'));
      expect((await loadNote(db, 'en.a1', 1, 2, '1'))!.text, 'note of 1:2');
      final other = (await loadNote(db, 'en.a2', 2, 1, '1'))!;
      expect((other.text, other.edition, other.surah, other.ayah), ('note of 2:1', 'Noted', 2, 1));
      await db.delete('quran_commentary', where: 'seq = 2');
      expect((await loadNote(db, 'en.a1', 1, 2, '1'))!.ayah, 1, reason: 'the same number elsewhere in the surah');
      expect(await loadNote(db, 'en.a1', 1, 1, '1-A'), isNull);
      expect(await loadNote(db, 'en.b', 1, 1, '1'), isNull);
    });

    test('markers', () {
      expect([for (final m in noteMarker.allMatches('a[^1] b[^25a][^2122-A] [x] ^3')) m[1]], ['1', '25a', '2122-A']);
    });
  });

  group('Verse screen', () {
    testWidgets('a tap on a marker opens its note', (tester) async {
      settings.verseTranslations = ['en.a1'];
      await pumpVerse(tester, 1, 1);
      expect(find.textContaining('[^'), findsNothing, reason: 'markers are drawn as numbers');
      await tester.tap(marker('en.a1', '1:1', '1'));
      await tester.pumpAndSettle();
      expect(find.byKey(const ValueKey('note_sheet')), findsOneWidget);
      expect(find.text('Note 1  ·  1:1'), findsOneWidget);
      expect(find.text('Author A · Noted'), findsWidgets);
      expect(find.text('first great note'), findsOneWidget, reason: 'emphasis is italic, without its stars');
      expect(find.text('its second paragraph'), findsOneWidget);
    });

    testWidgets('a reference that the print numbers otherwise shows the verse in the app beside it', (tester) async {
      await db.update('quran_commentary', {
        'text': '*Cf.* [v. 85](quran:5:82) and [v. 4-5](quran:5:3-5), *see* ii. 4',
      }, where: "note_no = '1' AND seq = 1");
      settings.verseTranslations = ['en.a1'];
      await pumpVerse(tester, 1, 1);
      await tester.tap(marker('en.a1', '1:1', '1'));
      await tester.pumpAndSettle();
      expect(find.text('Cf. v. 85 [5:82] and v. 4-5 [5:3\u20135], see ii. 4'), findsOneWidget);
      expect(find.byKey(const ValueKey('reference_note')), findsOneWidget);
    });

    testWidgets("the page of the print stands beside the translator's name, where it is known", (tester) async {
      await db.execute(
        'CREATE TABLE quran_translation_page (edition_id TEXT, surah_no INTEGER, ayah_no INTEGER, page INTEGER, '
        'last_page INTEGER)',
      );
      await db.insert('quran_translation_page', {
        'edition_id': 'en.a1',
        'surah_no': 1,
        'ayah_no': 1,
        'page': 14,
        'last_page': 15,
      });
      await db.insert('quran_translation_page', {
        'edition_id': 'en.b',
        'surah_no': 2,
        'ayah_no': 1,
        'page': 17,
        'last_page': 17,
      });
      settings.verseTranslations = ['en.a1', 'en.b'];
      await pumpVerse(tester, 1, 1);
      expect(find.text('pp. 14\u201315'), findsOneWidget);
      expect(find.byKey(const ValueKey('print_page_en.a1_1:1')), findsOneWidget);
      expect(find.byKey(const ValueKey('print_page_en.b_1:1')), findsNothing);
      // The ruku view reads them as well.
      final ayah = await tester.runAsync(() => SqlContextSource(db, base.surahs).basmala(['en.a1', 'en.b']));
      expect(ayah!.pages, {'en.a1': '14-15'});
    });

    testWidgets("letters underlined in the print are, in a verse and in a note, without the marks", (tester) async {
      await db.update('quran_translation_text', {
        'text': 'at __z__uhr[^1] pray',
      }, where: "edition_id = 'en.a1' AND surah_no = 1 AND ayah_no = 1");
      await db.update('quran_commentary', {'text': 'The *__z__uhr* of a__dh__an'}, where: "note_no = '1' AND seq = 1");
      List<String?> lined() {
        final out = <String?>[];
        for (final p in tester.renderObjectList<RenderParagraph>(find.byType(RichText))) {
          p.text.visitChildren((s) {
            if (s is TextSpan && s.style?.decoration == TextDecoration.underline) out.add(s.text);
            return true;
          });
        }
        return out;
      }

      settings.verseTranslations = ['en.a1'];
      await pumpVerse(tester, 1, 1);
      expect(lined(), ['z']);
      await tester.tap(marker('en.a1', '1:1', '1'));
      await tester.pumpAndSettle();
      expect(find.text('The zuhr of adhan'), findsOneWidget);
      expect(lined(), ['z', 'z', 'dh']);
      expect(find.textContaining('__', findRichText: true), findsNothing);
    });

    testWidgets("a note says its own page of the print", (tester) async {
      await db.execute(
        'CREATE TABLE quran_note_page (edition_id TEXT, surah_no INTEGER, ayah_no INTEGER, note_no TEXT, page INTEGER, '
        'last_page INTEGER)',
      );
      await db.insert('quran_note_page', {
        'edition_id': 'en.a1',
        'surah_no': 1,
        'ayah_no': 1,
        'note_no': '1',
        'page': 15,
        'last_page': 15,
      });
      settings.verseTranslations = ['en.a1'];
      await pumpVerse(tester, 1, 1);
      expect(find.text('p. 15'), findsNothing);
      await tester.tap(marker('en.a1', '1:1', '1'));
      await tester.pumpAndSettle();
      expect(find.text('p. 15'), findsOneWidget);
      expect(await notePage(db, 'en.a1', 1, 1, '1-A'), '', reason: 'a note added since: its page is not known yet');
      expect(await notePage(db, 'en.b', 1, 1, '1'), isNull, reason: 'an edition whose notes have no pages');
    });

    testWidgets('a marker whose note the source lacks says so', (tester) async {
      settings.verseTranslations = ['en.a1'];
      await pumpVerse(tester, 1, 1);
      await tester.tap(marker('en.a1', '1:1', '1-A'));
      await tester.pumpAndSettle();
      expect(find.textContaining('This note is missing'), findsOneWidget);
    });

    testWidgets('a marker is no wider than its number needs and does not make its line taller', (tester) async {
      settings.verseTranslations = ['en.a1', 'en.b'];
      await pumpVerse(tester, 2, 1);
      final box = tester.getSize(marker('en.a1', '2:1', '1'));
      // The test font's digit is as wide as its size, 11.2; what widens the tap is after the number (below).
      expect(box.width, inInclusiveRange(11, 14));
      // The last ancestor is the whole translation; inside it, the word and its number are a text of their own.
      final text = find.ancestor(of: marker('en.a1', '2:1', '1'), matching: find.byType(RichText)).last;
      final noted = tester.getSize(text);
      expect(noted.height, tester.getSize(find.text('bee 2:1')).height);
    });

    testWidgets('the punctuation follows the number closely, and it or the space after opens the note too', (
      tester,
    ) async {
      final opened = <String>[];
      const style = TextStyle(fontSize: 20, height: 1.5);
      await tester.pumpWidget(
        await base.app(
          settings,
          Scaffold(
            body: Align(
              alignment: Alignment.topLeft,
              child: TranslationText(
                'ab[^19]. cd[^2] ef',
                db: db,
                editionId: 'x',
                surah: 1,
                ayah: 1,
                onNote: opened.add,
                style: style,
              ),
            ),
          ),
        ),
      );
      final full = _wordBox(tester, '.'), number = tester.getRect(find.text('19'));
      expect(full.left - number.right, inInclusiveRange(0, style.fontSize! * 0.1), reason: 'issue 106');
      await tester.tapAt(full.center);
      final second = tester.getRect(marker('x', '1:1', '2'));
      await tester.tapAt(second.center);
      await tester.tapAt(Offset(second.right + 8, second.center.dy)); // the space before "ef"
      await tester.tapAt(_wordBox(tester, 'ef').center);
      expect(opened, ['19', '2', '2'], reason: 'the words are no buttons');
    });

    testWidgets('a number stays on the line of its word, with the marks after it, at any width', (tester) async {
      const words = 'ab cd[^1] ef, gh[^12]. ij kl; mn[^3][^4]\u201D op qr st [^5] uv';
      Future<void> draw(double width, {String text = words, bool rtl = false}) => tester.pumpWidget(
        SettingsScope(
          settings: settings,
          child: MaterialApp(
            theme: themeFor(Palette.light, Brightness.light),
            home: Align(
              alignment: Alignment.topLeft,
              child: SizedBox(
                width: width,
                child: TranslationText(
                  text,
                  db: db,
                  editionId: 'x',
                  surah: 1,
                  ayah: 1,
                  rtl: rtl,
                  style: const TextStyle(fontSize: 16, height: 1.5),
                ),
              ),
            ),
          ),
        ),
      );
      // The number's box and its word are one piece of the line: nothing can part them.
      double line(String n) => tester.getCenter(marker('x', '1:1', n)).dy;
      for (final rtl in [false, true]) {
        for (var width = 120.0; width < 420; width += 7) {
          await draw(width, rtl: rtl);
          for (final (n, word) in [('1', 'cd'), ('12', 'gh'), ('3', 'mn'), ('4', 'mn'), ('5', 'st')]) {
            final at = _wordBox(tester, word);
            expect(line(n), inInclusiveRange(at.top - 2, at.bottom + 2), reason: 'note $n, $width wide');
          }
        }
      }
    });

    testWidgets('a line of one word with a number is as tall as any other', (tester) async {
      Future<double> height(String text) async {
        await tester.pumpWidget(
          await base.app(
            settings,
            Scaffold(
              body: Align(
                child: TranslationText(
                  text,
                  db: db,
                  editionId: 'x',
                  surah: 1,
                  ayah: 1,
                  style: const TextStyle(fontSize: 16, height: 1.5),
                ),
              ),
            ),
          ),
        );
        return tester.getSize(find.byType(RichText).first).height;
      }

      for (final (noted, plain) in [
        ('ab[^1]', 'ab'),
        ('ab\ncd[^1]', 'ab\ncd'),
        ('ab\ncd,[^1]\nef', 'ab\ncd,\nef'),
        ('ab[^1]\ncd ef[^2] gh', 'ab\ncd ef gh'),
      ]) {
        expect(await height(noted), await height(plain), reason: noted);
      }
    });

    testWidgets('the reader chooses the translations from the app bar; the choice is kept', (tester) async {
      settings.verseTranslations = ['en.b'];
      await pumpVerse(tester, 1, 1);
      expect(find.text('bee 1:1'), findsOneWidget);
      expect(find.text('uno'), findsNothing);
      await tester.tap(find.byKey(const ValueKey('verse_translations')));
      await tester.pumpAndSettle();
      expect(find.byKey(const ValueKey('verse_tr_en.a3')), findsNothing, reason: 'a copy is not offered');
      await tester.tap(find.byKey(const ValueKey('verse_tr_en.a2')));
      await tester.pumpAndSettle();
      expect(settings.verseTranslations, ['en.b', 'en.a2'], reason: 'a new one goes last');
      expect(find.text('uno'), findsOneWidget);
      expect((await Settings.load()).verseTranslations, ['en.b', 'en.a2']);
    });

    testWidgets("the translations are shown in the reader's order, which a handle changes", (tester) async {
      settings.verseTranslations = ['en.b', 'en.a2'];
      await pumpVerse(tester, 1, 1);
      double top(String text) => tester.getTopLeft(find.text(text)).dy;
      expect(top('bee 1:1'), lessThan(top('uno')));
      await tester.tap(find.byKey(const ValueKey('verse_translations')));
      await tester.pumpAndSettle();
      expect(
        tester.getTopLeft(find.byKey(const ValueKey('verse_tr_en.b'))).dy,
        lessThan(tester.getTopLeft(find.byKey(const ValueKey('verse_tr_en.a2'))).dy),
        reason: 'the chosen ones first, in their order',
      );
      expect(
        tester.getTopLeft(find.byKey(const ValueKey('verse_tr_en.a2'))).dy,
        lessThan(tester.getTopLeft(find.byKey(const ValueKey('verse_tr_en.a1'))).dy),
        reason: 'then the others',
      );
      await tester.timedDrag(
        find.byKey(const ValueKey('verse_tr_drag_en.a2')),
        const Offset(0, -120),
        const Duration(milliseconds: 400),
      );
      await tester.pumpAndSettle();
      expect(settings.verseTranslations, ['en.a2', 'en.b']);
      Navigator.of(tester.element(find.byKey(const ValueKey('verse_tr_sheet')))).pop();
      await tester.pumpAndSettle();
      expect(top('uno'), lessThan(top('bee 1:1')));
    });

    test('a choice saved before copies were hidden shows the kept editions, each once', () {
      settings.verseTranslations = ['en.yusufali', 'en.sahih', 'en.yusuf-ali-commentary-1938', 'en.pickthall'];
      expect(settings.verseTranslations, ['en.yusuf-ali-commentary-1938', 'en.sahih', 'en.pickthall-meaning-1930']);
      settings.contextTranslations = ['en.pickthall', 'en.wahiduddin'];
      expect(settings.contextTranslations, ['en.pickthall-meaning-1930', 'en.wahiduddin-khan-goodword-2016']);
      settings.verseTranslations = [];
      expect(settings.verseTranslations, isEmpty);
    });

    test('by default, the translations shown before the corpus editions came', () {
      expect(settings.verseTranslations, Settings.verseTranslationsDefault);
    });
  });

  testWidgets('Settings has a row for each screen, which opens its list', (tester) async {
    tester.view.physicalSize = const Size(500, 3000);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.reset);
    await tester.pumpWidget(await base.app(settings, SettingsScreen(content: content)));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const ValueKey('verse_tr_list')));
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const ValueKey('verse_tr_en.a1')));
    await tester.pumpAndSettle();
    expect(settings.verseTranslations, ['en.a1']);
    expect(settings.contextTranslations, ['en.sahih'], reason: 'the two choices are separate');
  });

  testWidgets('the Contextual view: a marker opens its note, the rest of the ayah its verse', (tester) async {
    final source = SqlContextSource(db, base.surahs);
    final verses = <(int, int)>[];
    tester.view.physicalSize = const Size(500, 1600);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.reset);
    final division = (await source.divisions()).first;
    await tester.pumpWidget(
      SettingsScope(
        settings: settings,
        child: MaterialApp(
          theme: themeFor(Palette.light, Brightness.light),
          builder: (context, child) => Directionality(textDirection: TextDirection.rtl, child: child!),
          home: ContextualScreen(
            source: source,
            division: division,
            unit: 1,
            translations: const ['en.a2'],
            onUnit: (_) {},
            openVerse: (context, s, a, d) async {
              verses.add((s, a));
              return null;
            },
          ),
        ),
      ),
    );
    await tester.pumpAndSettle();
    await tester.tap(marker('en.a2', '1:2', '1'));
    await tester.pumpAndSettle();
    expect(find.text('note of 1:2'), findsOneWidget);
    expect(verses, isEmpty);
    await tester.tapAt(const Offset(250, 20)); // above the sheet: closes it
    await tester.pumpAndSettle();
    await tester.tap(find.byKey(const ValueKey('cx_arabic_1:2')));
    await tester.pumpAndSettle();
    expect(verses, [(1, 2)]);
  });

  // The real content database, if app_bundle.py has built it.
  const asset = 'assets/content.sqlite';
  group('real data', skip: File(asset).existsSync() ? null : 'run app_bundle.py first: $asset is missing', () {
    late Database real;
    setUpAll(() async {
      real = await databaseFactoryFfiNoIsolate.openDatabase(
        File(asset).absolute.path,
        options: OpenDatabaseOptions(readOnly: true),
      );
    });
    tearDownAll(() => real.close());

    test('17 translations to choose from: 3 Tanzil, 11 corpus, 2 from prints, 1 typed (7 are copies)', () async {
      final ts = await loadTranslations(real);
      expect(ts.length, 17);
      expect({for (final t in ts) t.language + t.translator}.length, 17, reason: 'every name is different');
      expect(
        [
          for (final t in ts)
            if (t.hasNotes) t.id,
        ],
        [
          'en.m-asad-message-2003',
          'en.maududi-meaning-quran',
          'en.maududi-towards-understanding-quran',
          'en.pickthall-meaning-1930',
          'en.yusuf-ali-commentary-1938',
        ],
      );
      expect(ts.map((t) => t.id), containsAll(Settings.verseTranslationsDefault));
      expect(
        [
          for (final t in ts)
            if (t.translator == 'Maulana Wahiduddin Khan') (t.id, t.language, t.rtl),
        ],
        [('en.wahiduddin-khan-goodword-2016', 'en', false), ('ur.wahiduddin-khan-goodword-2023', 'ur', true)],
      );
    });

    test('a hidden translation that was once offered opens the edition kept in its place', () async {
      final copies = {
        for (final r in await real.rawQuery(
          "SELECT edition_id, duplicate_of FROM edition WHERE duplicate_of IS NOT NULL AND source = 'Tanzil.net'",
        ))
          r['edition_id']: r['duplicate_of'],
      };
      expect(keptEditions, copies);
      expect([for (final t in await loadTranslations(real)) t.id], containsAll(keptEditions.values));
    });

    test('every marker opens a note, but the 5 the sources lack', () async {
      final missing = <String, int>{};
      for (final t in await loadTranslations(real)) {
        if (!t.hasNotes) continue;
        final rows = await real.rawQuery(
          "SELECT surah_no, ayah_no, text FROM quran_translation_text WHERE edition_id = ? AND text LIKE '%[^%' "
          'AND surah_no IN (2, 12, 18, 28, 41, 48, 71, 114)',
          [t.id],
        );
        for (final r in rows) {
          for (final m in noteMarker.allMatches(r['text'] as String)) {
            final note = await loadNote(real, t.id, r['surah_no'] as int, r['ayah_no'] as int, m[1]!);
            if (note == null) missing.update(t.id, (n) => n + 1, ifAbsent: () => 1);
          }
        }
      }
      // The report of script 13 lists them: in these surahs, 2 of Maududi's 5.
      expect(missing, {'en.maududi-meaning-quran': 2});
    });
  });
}
