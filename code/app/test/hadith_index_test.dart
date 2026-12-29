import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:mushaf_study/src/content.dart';
import 'package:mushaf_study/src/hadith_chapter.dart';
import 'package:mushaf_study/src/hadith_index.dart';
import 'package:mushaf_study/src/settings.dart';
import 'package:mushaf_study/src/surah_art.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:sqflite_common_ffi/sqflite_ffi.dart';

const _bab = '\u0628\u0627\u0628';

void main() {
  test('chapters: position of the first hadith, count, number range; empty chapters kept', () {
    final chapters = HadithChapter.place(
      [(10, null, '$_bab 1'), (11, null, '$_bab 2'), (12, '3', ''), (13, null, '$_bab 4')],
      [(10, '1'), (10, '2'), (12, null), (12, '3'), (13, '5'), (13, '4')],
    );
    expect(
      [for (final c in chapters) (c.chapterNo, c.index, c.count, c.first, c.last)],
      [
        (10, 0, 2, '1', '2'),
        (11, null, 0, null, null),
        (12, 2, 2, '3', '3'),
        (13, 4, 2, '5', '4'), // reading order, as the book's range
      ],
    );
  });

  // issue 97: a reference may come by the right number or by the one the copy (and the print) has
  test('a hadith is found by its number or by its copy\'s, every chain of it, in reading order', () async {
    sqfliteFfiInit();
    final db = await databaseFactoryFfi.openDatabase(inMemoryDatabasePath);
    addTearDown(db.close);
    await db.execute('CREATE TABLE hadith (key TEXT, collection TEXT, seq INT)');
    await db.execute('CREATE TABLE hadith_ref (hadith_key TEXT, scheme TEXT, value TEXT)');
    for (final (key, seq) in [('muslim:7', 7), ('muslim:5', 5), ('muslim:6', 6), ('bukhari:5', 5)]) {
      await db.insert('hadith', {'key': key, 'collection': key.split(':')[0], 'seq': seq});
    }
    for (final (key, scheme, value) in [
      ('muslim:5', 'abd_al_baqi', '2575'),
      ('muslim:5', 'abd_al_baqi_copy', '4575'),
      ('muslim:7', 'abd_al_baqi', '2575'), // a further chain of the same hadith
      ('muslim:6', 'abd_al_baqi', '4575'),
      ('muslim:6', 'abd_al_baqi_fawaz', '2575'), // sunnah.com's: not a print's
      ('bukhari:5', 'print_number', '2575'),
    ]) {
      await db.insert('hadith_ref', {'hadith_key': key, 'scheme': scheme, 'value': value});
    }
    expect(await hadithKeysByNumber(db, 'muslim', '2575'), ['muslim:5', 'muslim:7']);
    expect(await hadithKeysByNumber(db, 'muslim', '4575'), ['muslim:5', 'muslim:6']);
    expect(await hadithKeysByNumber(db, 'muslim', ' \u0662\u0665\u0667\u0665 '), ['muslim:5', 'muslim:7']);
    expect(await hadithKeysByNumber(db, 'bukhari', '2575'), ['bukhari:5']);
    expect(await hadithKeysByNumber(db, 'muslim', '9'), isEmpty);
  });

  test('a hadith with two numbers counts once, so the chapters after it open at their own hadith', () async {
    sqfliteFfiInit();
    final db = await databaseFactoryFfi.openDatabase(inMemoryDatabasePath);
    addTearDown(db.close);
    await db.execute('CREATE TABLE hadith (key TEXT, collection TEXT, book_no INT, chapter_no INT, seq INT)');
    await db.execute('CREATE TABLE hadith_ref (hadith_key TEXT, scheme TEXT, value TEXT)');
    await db.execute(
      'CREATE TABLE hadith_chapter (collection TEXT, chapter_no INT, book_no INT, number TEXT, title_ar TEXT, '
      'intro_ar TEXT, margin_ar TEXT, seq INT)',
    );
    // chapter 4: text and no hadith (Muslim's introduction, Malik's statements); chapter 2: its heading
    // only in the print's notes (issue 98); chapter 19: a heading the copy adds (issue 101), numbered after
    // the others but listed in the print's order (seq)
    for (final (c, n, t, intro, margin, seq) in [
      (1, '1', 'a', '', null, 1),
      (2, null, '', '', 'b', 2),
      (19, null, 'h', '', null, 3),
      (3, '2', 'c', 'x', null, 4),
      (4, '3', 'd @QB@e@QE@', 'y @QB@z@QE@', null, 5),
    ]) {
      await db.insert('hadith_chapter', {
        'collection': 'muslim',
        'chapter_no': c,
        'book_no': 5,
        'number': n,
        'title_ar': t,
        'intro_ar': intro,
        'margin_ar': margin,
        'seq': seq,
      });
    }
    // hadith 1-2 in chapter 1, 3 in chapter 2, 4 in chapter 3; hadith 2 has two fawazahmed0 numbers;
    // hadith 3 has none printed, only sunnah.com's: the print's numbers only (2026-12-23)
    for (final (seq, chapter) in [(1, 1), (2, 1), (3, 2), (4, 3)]) {
      await db.insert('hadith', {
        'key': 'muslim:$seq',
        'collection': 'muslim',
        'book_no': 5,
        'chapter_no': chapter,
        'seq': seq,
      });
      if (seq != 3) {
        await db.insert('hadith_ref', {'hadith_key': 'muslim:$seq', 'scheme': 'abd_al_baqi', 'value': '${seq + 10}'});
      }
    }
    await db.insert('hadith_ref', {'hadith_key': 'muslim:3', 'scheme': 'abd_al_baqi_fawaz', 'value': '13'});
    await db.insert('hadith_ref', {'hadith_key': 'muslim:2', 'scheme': 'abd_al_baqi_fawaz', 'value': '12'});
    await db.insert('hadith_ref', {'hadith_key': 'muslim:2', 'scheme': 'abd_al_baqi_fawaz', 'value': '12.1'});

    var chapters = await HadithChapter.query(db, 'abd_al_baqi', 'muslim', 5);
    expect([for (final c in chapters) c.marks], everyElement(isEmpty)); // a build without hadith_heading_note
    // the footnote marks a heading cites (Musnad Ahmad's; issue 127)
    await db.execute(
      'CREATE TABLE hadith_heading_note (collection TEXT, kind TEXT, number INT, seq INT, page TEXT, mark TEXT, '
      'text TEXT)',
    );
    for (final (kind, number, seq, mark) in [('chapter', 3, 1, '1'), ('chapter', 3, 2, '2'), ('book', 5, 1, '1')]) {
      await db.insert('hadith_heading_note', {
        'collection': 'muslim',
        'kind': kind,
        'number': number,
        'seq': seq,
        'page': '1:1',
        'mark': mark,
        'text': 'n',
      });
    }
    chapters = await HadithChapter.query(db, 'abd_al_baqi', 'muslim', 5);
    expect(
      [for (final c in chapters) c.marks],
      [
        [],
        [],
        [],
        ['1', '2'],
        [],
      ],
    );
    expect(await headingMarks(db, 'muslim', 'book'), {
      5: ['1'],
    });
    expect(await headingMarks(db, 'muslim', 'chapter', number: 4), isEmpty);
    expect(
      [for (final c in chapters) (c.chapterNo, c.index, c.count, c.first, c.last, c.hasText)],
      [
        (1, 0, 2, '11', '12', false),
        (2, 2, 1, null, null, false),
        (19, null, 0, null, null, false),
        (3, 3, 1, '14', '14', true),
        (4, null, 0, null, null, true),
      ],
    );
    final text = await HadithChapterText.query(db, 'muslim', 4);
    expect((text?.titleAr, text?.textAr), ('d e', 'y z')); // the digitisation's Quran markers hidden
    expect(chapters.last.titleAr, 'd e');
    expect([for (final c in chapters) c.marginAr], ['', 'b', '', '', '']);
    expect((await HadithChapterText.query(db, 'muslim', 2))?.marginAr, 'b');
    expect(await HadithChapterText.query(db, 'muslim', 9), isNull);
  });

  // the user, 2026-12-29: Musnad Ahmad's book 12, "[continuation of Musnad al-Ansar] (1)", lists with neither
  testWidgets('the lists leave out the footnote marks a heading cites, and a whole bracket with them', (tester) async {
    SharedPreferences.setMockInitialValues({});
    final settings = await Settings.load();
    const one = '\u0661';
    await tester.pumpWidget(
      MaterialApp(
        theme: themeFor(Palette.light, Brightness.light),
        home: SettingsScope(
          settings: settings,
          child: Scaffold(
            body: BookIndex(
              books: const [
                HadithBook(12, null, '[$_bab a] ($one)', null, 3, '1', '3', marks: ['1']),
              ],
              chapters: (b) async => const [
                HadithChapter(5, null, '$_bab b ($one)', 0, 3, '1', '3', marks: ['1']),
              ],
              onOpen: (_, _) {},
            ),
          ),
        ),
      ),
    );
    String shown(String key) => tester.widget<Text>(find.byKey(ValueKey(key))).textSpan!.toPlainText();
    expect(shown('book_title_12'), '$_bab a');
    await tester.tap(find.byKey(const ValueKey('chapters_12')));
    await tester.pumpAndSettle();
    expect(shown('chapter_title_5'), '$_bab b');
  });

  testWidgets('a book opens at its start; its arrow lists the chapters, which open at theirs', (tester) async {
    SharedPreferences.setMockInitialValues({});
    final settings = await Settings.load();
    const books = [
      HadithBook(1, '1', 'b1', 'Revelation', 7, '1', '7'),
      HadithBook(2, '2', 'b2', 'Belief', 3, '8', '10'),
    ];
    final asked = <int>[];
    final opened = <(int, int)>[];
    final openedText = <(int, int)>[];
    await tester.pumpWidget(
      MaterialApp(
        theme: themeFor(Palette.light, Brightness.light),
        home: SettingsScope(
          settings: settings,
          child: Scaffold(
            body: BookIndex(
              books: books,
              chapters: (b) async {
                asked.add(b.bookNo);
                return const [
                  HadithChapter(5, null, '$_bab a', 0, 4, '1', '4'),
                  HadithChapter(6, null, '$_bab b', null, 0, null, null),
                  HadithChapter(7, null, '$_bab c', 4, 3, '5', '7'),
                  HadithChapter(8, null, '$_bab d', null, 0, null, null, hasText: true),
                ];
              },
              onOpen: (b, i) => opened.add((b.bookNo, i)),
              onOpenChapter: (b, ch) => openedText.add((b.bookNo, ch.chapterNo)),
            ),
          ),
        ),
      ),
    );
    expect(find.byKey(const ValueKey('chapter_5')), findsNothing);

    await tester.tap(find.byKey(const ValueKey('book_2')));
    expect(opened, [(2, 0)]);

    await tester.tap(find.byKey(const ValueKey('chapters_1')));
    await tester.pumpAndSettle();
    expect(asked, [1]);
    expect(find.byKey(const ValueKey('chapter_5')), findsOneWidget);
    expect(find.textContaining('no hadith of its own'), findsOneWidget);
    expect(find.textContaining('Unnumbered'), findsNothing); // no chapter has a number (Bukhari)

    await tester.tap(find.byKey(const ValueKey('chapter_7')));
    await tester.tap(find.byKey(const ValueKey('chapter_6'))); // no hadith, no text: nothing to open
    expect(opened, [(2, 0), (1, 4)]);
    expect(openedText, isEmpty);
    // text and no hadith: its own page
    expect(
      find.descendant(
        of: find.byKey(const ValueKey('chapter_8')),
        matching: find.textContaining('Text only, no hadith'),
      ),
      findsOneWidget,
    );
    await tester.tap(find.byKey(const ValueKey('chapter_8')));
    expect(openedText, [(1, 8)]);
    expect(opened, [(2, 0), (1, 4)]);

    // closing hides the chapters; opening again uses the ones already loaded
    await tester.tap(find.byKey(const ValueKey('chapters_1')));
    await tester.pumpAndSettle();
    expect(find.byKey(const ValueKey('chapter_5')), findsNothing);
    await tester.tap(find.byKey(const ValueKey('chapters_1')));
    await tester.pumpAndSettle();
    expect(find.byKey(const ValueKey('chapter_5')), findsOneWidget);
    expect(asked, [1]);
  });

  // the user, 2026-12-27: Muslim's and al-Nasa'i's headings under a Bismillah with their number, a 0 at Ibn
  // Majah's preface
  testWidgets("the lists' titles without the print's Bismillah and number; no number 0", (tester) async {
    SharedPreferences.setMockInitialValues({});
    final settings = await Settings.load();
    const bism = '\uFDFD';
    await tester.pumpWidget(
      MaterialApp(
        theme: themeFor(Palette.light, Brightness.light),
        home: SettingsScope(
          settings: settings,
          child: Scaffold(
            body: BookIndex(
              books: const [
                HadithBook(0, '0', '[$_bab a]', 'Preface', 2, '1', '2'),
                HadithBook(3, '3', '$bism [\u0663] $_bab b', 'Three', 1, '3', '3'),
              ],
              chapters: (b) async => const [HadithChapter(9, null, '$bism [\u0663] $_bab b', 0, 1, '3', '3')],
              onOpen: (_, _) {},
            ),
          ),
        ),
      ),
    );
    expect(find.byType(SurahNumber), findsOneWidget); // book 3's; the preface has none
    expect(find.text('$_bab a', findRichText: true), findsOneWidget);
    expect(find.text('$_bab b', findRichText: true), findsOneWidget);
    await tester.tap(find.byKey(const ValueKey('chapters_3')));
    await tester.pumpAndSettle();
    expect(find.text('$_bab b', findRichText: true), findsNWidgets(2)); // the book and its first chapter
    expect(find.textContaining(bism, findRichText: true), findsNothing);
  });

  testWidgets('a chapter the print leaves unnumbered says which numbered one it follows', (tester) async {
    SharedPreferences.setMockInitialValues({});
    final settings = await Settings.load();
    await tester.pumpWidget(
      MaterialApp(
        theme: themeFor(Palette.light, Brightness.light),
        home: SettingsScope(
          settings: settings,
          child: Scaffold(
            body: BookIndex(
              books: const [HadithBook(5, '4', 'b', 'Prayers', 9, '1', '9')],
              chapters: (b) async => const [
                HadithChapter(1, null, '', 0, 1, '1', '1'), // the book's opening, before its first baab
                HadithChapter(2, '11', '$_bab a', 1, 4, '2', '5'),
                HadithChapter(3, null, '$_bab b', 5, 2, '6', '7'), // Muslim's "* baab"
                HadithChapter(4, '12', '$_bab c', 7, 2, '8', '9'),
                HadithChapter(5, '13', '', 9, 1, '10', '10', marginAr: '$_bab d'), // its heading in the notes only
              ],
              onOpen: (_, _) {},
            ),
          ),
        ),
      ),
    );
    await tester.tap(find.byKey(const ValueKey('chapters_5')));
    await tester.pumpAndSettle();
    expect(find.textContaining('Unnumbered'), findsOneWidget);
    expect(
      find.descendant(
        of: find.byKey(const ValueKey('chapter_3')),
        matching: find.textContaining('Unnumbered, after Baab 11'),
      ),
      findsOneWidget,
    );
    expect(
      find.descendant(of: find.byKey(const ValueKey('chapter_4')), matching: find.textContaining('Baab 12')),
      findsOneWidget,
    );
    expect(
      find.descendant(
        of: find.byKey(const ValueKey('chapter_5')),
        matching: find.textContaining("heading in the print's notes only"),
      ),
      findsOneWidget,
    );
    expect(find.textContaining('$_bab d', findRichText: true), findsOneWidget);
  });

  testWidgets('a chapter page shows the title and text of the chapter', (tester) async {
    SharedPreferences.setMockInitialValues({});
    final settings = await Settings.load();
    const intro = '\u0642\u0627\u0644 \u0645\u0627\u0644\u0643';
    await tester.pumpWidget(
      MaterialApp(
        theme: themeFor(Palette.light, Brightness.light),
        home: SettingsScope(
          settings: settings,
          child: HadithChapterScreen(title: 'Malik', load: () async => const HadithChapterText('$_bab a', intro)),
        ),
      ),
    );
    await tester.pumpAndSettle();
    expect(find.text('Malik'), findsOneWidget);
    expect(find.byKey(const ValueKey('hadith_chapter_title')), findsOneWidget);
    expect(find.textContaining(intro, findRichText: true), findsOneWidget);
    expect(find.textContaining('$_bab a', findRichText: true), findsOneWidget);
    expect(find.byKey(const ValueKey('hadith_chapter_margin_label')), findsNothing);
  });

  testWidgets("a chapter page whose heading is in the print's notes only says so", (tester) async {
    SharedPreferences.setMockInitialValues({});
    final settings = await Settings.load();
    await tester.pumpWidget(
      MaterialApp(
        theme: themeFor(Palette.light, Brightness.light),
        home: SettingsScope(
          settings: settings,
          child: HadithChapterScreen(
            title: 'Bukhari',
            load: () async => const HadithChapterText('', 'x', marginAr: '$_bab e'),
          ),
        ),
      ),
    );
    await tester.pumpAndSettle();
    expect(find.byKey(const ValueKey('hadith_chapter_margin_label')), findsOneWidget);
    expect(find.textContaining('$_bab e', findRichText: true), findsOneWidget);
  });
}
