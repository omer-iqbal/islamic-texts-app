// The hadith screen (the user, 2026-12-23, 2026-12-25): the hadith with its vowels by default, hidden on
// request (a reading aid); the sources' vowels labelled as not from the print; the header with the print's own number only, and
// the English as its source has it, marked where less than half its Arabic is the same.
import 'dart:io';

import 'package:flutter/rendering.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:mushaf_study/src/content.dart';
import 'package:mushaf_study/src/hadith.dart';
import 'package:mushaf_study/src/hadith_note.dart';
import 'package:mushaf_study/src/settings.dart';
import 'package:path/path.dart' as p;
import 'package:shared_preferences/shared_preferences.dart';
import 'package:sqflite_common_ffi/sqflite_ffi.dart';

import 'mushaf_choice_test.dart' as base;
import 'notes_test.dart' as notes;

// made-up words: qal as printed, and with the vowels a source gives
const qal = '\u0642\u0627\u0644', qalV = '\u0642\u064E\u0627\u0644\u064E';
const naam = '\u0646\u0639\u0645';

/// Muslim 1, whose print gives only its number in the book (3); sunnah.com's is 8.
Future<Database> makeHadithDb(String path) async {
  final h = await databaseFactoryFfiNoIsolate.openDatabase(path);
  await h.execute(
    'CREATE TABLE hadith (key TEXT, collection TEXT, seq INT, book_no INT, chapter_no INT, vol TEXT, page TEXT)',
  );
  await h.execute(
    'CREATE TABLE hadith_chapter (collection TEXT, chapter_no INT, title_ar TEXT, intro_ar TEXT, margin_ar TEXT)',
  );
  await h.execute('CREATE TABLE hadith_ref (hadith_key TEXT, scheme TEXT, value TEXT)');
  await h.execute('CREATE TABLE hadith_text (hadith_key TEXT, words TEXT)');
  await h.execute(
    'CREATE TABLE hadith_translation (id TEXT, collection TEXT, language TEXT, translator TEXT, license TEXT, '
    'license_status TEXT, source_url TEXT, attribution TEXT)',
  );
  await h.execute(
    'CREATE TABLE hadith_translation_text (translation_id TEXT, hadith_key TEXT, seq INT, sunnah_number TEXT, text TEXT)',
  );
  await h.execute(
    'CREATE TABLE hadith_translation_place (translation_id TEXT, hadith_key TEXT, seq INT, sunnah_number TEXT, '
    'same REAL)',
  );
  await h.insert('hadith', {'key': 'muslim:1', 'collection': 'muslim', 'seq': 1, 'book_no': 1, 'chapter_no': 1});
  for (final (scheme, value) in [('print_number', '3'), ('abd_al_baqi_fawaz', '8.01'), ('sunnah_com', '8')]) {
    await h.insert('hadith_ref', {'hadith_key': 'muslim:1', 'scheme': scheme, 'value': value});
  }
  // text, pre, post, part, analysis, the print's form (empty: the same as text)
  await h.insert('hadith_text', {'hadith_key': 'muslim:1', 'words': '$qalV\t\t:\tm\t\t$qal\n$naam\t\t\tm\t\t'});
  await h.insert('hadith_translation', {'id': 'en.x.muslim', 'collection': 'muslim', 'translator': 'Translator X'});
  for (final (seq, n, text, same) in [(1, '8', 'He said', 0.3), (2, '9', 'Yes.', 0.9)]) {
    await h.insert('hadith_translation_text', {
      'translation_id': 'en.x.muslim',
      'hadith_key': 'muslim:1',
      'seq': seq,
      'sunnah_number': n,
      'text': text,
    });
    await h.insert('hadith_translation_place', {
      'translation_id': 'en.x.muslim',
      'hadith_key': 'muslim:1',
      'seq': seq,
      'sunnah_number': n,
      'same': same,
    });
  }
  return h;
}

void main() {
  late Directory dir;
  late Database db, hadith;
  late Settings settings;
  late Content content;

  setUp(() async {
    SharedPreferences.setMockInitialValues({});
    settings = await Settings.load();
    dir = await Directory.systemTemp.createTemp('hadith_screen_test');
    db = await notes.makeDb();
    hadith = await makeHadithDb(p.join(dir.path, 'hadith.sqlite'));
    content = await Content.forTest(db, await SharedPreferences.getInstance(), base.surahs, hadith: hadith);
  });
  tearDown(() async {
    await hadith.close();
    await db.close();
    await dir.delete(recursive: true);
  });

  Future<void> settle(WidgetTester tester) async {
    // The hadith database is a file: its reads finish in real time, not on the test's clock.
    for (var i = 0; i < 5; i++) {
      await tester.runAsync(() => Future<void>.delayed(const Duration(milliseconds: 20)));
      await tester.pumpAndSettle();
    }
  }

  Future<void> pumpHadith(
    WidgetTester tester, {
    Size size = const Size(500, 1400),
    double ratio = 1,
    List<String> keys = const ['muslim:1'],
  }) async {
    tester.view.physicalSize = size;
    tester.view.devicePixelRatio = ratio;
    addTearDown(tester.view.reset);
    await tester.pumpWidget(
      SettingsScope(
        settings: settings,
        child: MaterialApp(
          theme: themeFor(Palette.light, Brightness.light),
          builder: (context, child) => Directionality(textDirection: TextDirection.rtl, child: child!),
          home: HadithScreen(
            content: content,
            collection: const HadithCollection('muslim', '', 'Sahih Muslim'),
            book: const HadithBook(1, '1', '', 'Faith', 1, null, null),
            keys: keys,
            index: 0,
          ),
        ),
      ),
    );
    await settle(tester);
  }

  testWidgets('a text with the print\'s own forms: the vowels shown, said not to be from the print; hidden on '
      'request', (tester) async {
    await pumpHadith(tester);
    expect(find.text('$qalV:', findRichText: true), findsOneWidget);
    expect(find.text(naam, findRichText: true), findsOneWidget); // no vowels from any source: as printed
    expect(find.text('Vowels from Sanadset and sunnah.com, not from the print.'), findsOneWidget);

    await tester.tap(find.byKey(const ValueKey('hadith_vowels')));
    await settle(tester);
    expect(find.text('$qal:', findRichText: true), findsOneWidget);
    expect(find.text('$qalV:', findRichText: true), findsNothing);
    expect(find.byKey(const ValueKey('vowels_note')), findsNothing);
    expect((await SharedPreferences.getInstance()).getBool(hadithHideVowelsKey), isTrue);
  });

  testWidgets("a text from Shamela's copy: its vowels in it, the collection's note; the vowels hidden on request", (
    tester,
  ) async {
    await hadith.update('hadith_text', {'words': '$qalV\t\t:\tm\t\t\n$naam\t\t\tm\t\t'});
    await hadith.insert('hadith_chapter', {'collection': 'muslim', 'chapter_no': 1, 'title_ar': qalV, 'intro_ar': ''});
    await pumpHadith(tester);
    expect(find.text('$qalV:', findRichText: true), findsOneWidget);
    expect(find.byKey(const ValueKey('vowels_note')), findsNothing);
    expect(
      find.text(
        "Digital text: Shamela's copy of this print. Its vowel marks and spelling differ from the print in places.",
      ),
      findsOneWidget,
    );
    expect(hadithTextNote('abudawud'), endsWith('and so do some words of the isnad.'));
    expect(hadithTextNote('tirmidhi'), endsWith('some words of the isnad. A grading may also differ from the print.'));
    expect(hadithTextNote('nasai'), endsWith('in places.'));
    expect(
      hadithTextNote('sunan-darimi'),
      endsWith("words of the isnad. Of the editor's footnotes, the copy gives only his grading of each hadith."),
    );
    expect(hadithTextNote('musnad-ahmad'), endsWith('in places.'));
    expect(hadithTextNote('another'), isNull);

    await tester.tap(find.byKey(const ValueKey('hadith_vowels')));
    await settle(tester);
    expect(find.text('$qal:', findRichText: true), findsOneWidget); // the marks taken off, the letters kept
    expect(find.text(qal, findRichText: true), findsOneWidget); // the chapter title too
    expect(find.text('$qalV:', findRichText: true), findsNothing);
  });

  testWidgets('a new paragraph where the print starts a new line (issue 78); no key note for a plain key', (
    tester,
  ) async {
    await pumpHadith(tester);
    expect(find.byKey(const ValueKey('hadith_paragraph_1')), findsNothing); // a build without the table

    await hadith.execute('CREATE TABLE hadith_paragraph (hadith_key TEXT, position INT, why TEXT)');
    await hadith.insert('hadith_paragraph', {'hadith_key': 'muslim:1', 'position': 2, 'why': 'grading'});
    await pumpHadith(tester, keys: const ['muslim:1', 'muslim:1']); // a new page reads the table
    await tester.pumpWidget(const SizedBox());
    await pumpHadith(tester);
    final second = find.byKey(const ValueKey('hadith_paragraph_1'));
    expect(second, findsOneWidget);
    expect(find.descendant(of: second, matching: find.text(naam, findRichText: true)), findsOneWidget);
    expect(find.byKey(const ValueKey('hadith_key_note')), findsNothing);
  });

  testWidgets('the vowels stay hidden when the reader comes back', (tester) async {
    SharedPreferences.setMockInitialValues({hadithHideVowelsKey: true});
    await pumpHadith(tester);
    expect(find.text('$qal:', findRichText: true), findsOneWidget);
    expect(find.byKey(const ValueKey('vowels_note')), findsNothing);
  });

  testWidgets("the header has the print's number only; the English is marked where it may not match", (tester) async {
    await pumpHadith(tester);
    expect(find.text('Muslim in book 3  \u00B7  1 / 1'), findsOneWidget);
    expect(find.descendant(of: find.byType(AppBar), matching: find.textContaining('8')), findsNothing);
    expect(find.text('He said.'), findsOneWidget); // the final full stop is the app's
    expect(find.byKey(const ValueKey('english_doubtful_0')), findsOneWidget);
    expect(find.byKey(const ValueKey('english_doubtful_1')), findsNothing);
    expect(find.text('Yes.'), findsOneWidget);
  });

  // The phone run of 2026-12-23: beside the vowels button, "al-Bukhari 1543 · 31 / 255" was cut to
  // "al-Bukhari 1543 · 3...".
  testWidgets('the header fits on a phone, whole', (tester) async {
    await pumpHadith(
      tester,
      size: const Size(1080, 2340), // the Galaxy A16
      ratio: 2.625,
      keys: ['muslim:1', for (var i = 2; i <= 255; i++) 'muslim:$i'],
    );
    const title = 'Muslim in book 3  \u00B7  1 / 255';
    expect(find.text(title), findsOneWidget);
    expect(tester.renderObject<RenderParagraph>(find.text(title)).didExceedMaxLines, isFalse);
  });

  testWidgets('a hadith whose print has no number: the name and place, with no gap', (tester) async {
    await hadith.delete('hadith_ref', where: "scheme = 'print_number'");
    await pumpHadith(tester);
    expect(find.text('Muslim  \u00B7  1 / 1'), findsOneWidget);
  });

  test('a reference whose numbers are all 0 is not shown', () {
    for (final v in ['0:0', '0', '0.0']) {
      expect(hadithRefShown(v), isFalse, reason: v);
    }
    for (final v in ['1:1', '0:3', '10', '8.01', '1:36', '']) {
      expect(hadithRefShown(v), isTrue, reason: v);
    }
  });

  // sunnah.com's "0:0" (no book and number) on 424 hadith: hidden, the user 2026-12-23.
  testWidgets("sunnah.com's 0:0 is left out of the list of numbers", (tester) async {
    await hadith.insert('hadith_ref', {'hadith_key': 'muslim:1', 'scheme': 'sunnah_com_inbook', 'value': '0:0'});
    await pumpHadith(tester);
    expect(find.text('sunnah.com book:hadith'), findsNothing);
    expect(find.text('0:0'), findsNothing);
    expect(find.text('sunnah.com'), findsOneWidget); // the others stay

    await hadith.update('hadith_ref', {'value': '1:8'}, where: "scheme = 'sunnah_com_inbook'");
    await tester.pumpWidget(const SizedBox());
    await pumpHadith(tester);
    expect(find.text('sunnah.com book:hadith'), findsOneWidget);
    expect(find.text('1:8'), findsOneWidget);
  });

  // issue 98: a heading the print gives only in its notes
  testWidgets("a heading from the print's notes, under a label; the print's own title wins", (tester) async {
    await hadith.insert('hadith_chapter', {
      'collection': 'muslim',
      'chapter_no': 1,
      'title_ar': '',
      'intro_ar': '',
      'margin_ar': qalV,
    });
    await pumpHadith(tester);
    expect(find.byKey(const ValueKey('chapter_margin_label')), findsOneWidget);
    expect(find.text(qalV, findRichText: true), findsOneWidget);
    expect(find.byKey(const ValueKey('chapter_title')), findsNothing);
    expect(find.byKey(const ValueKey('hadith_no_text')), findsNothing);

    await hadith.update('hadith_chapter', {'title_ar': naam});
    await tester.pumpWidget(const SizedBox());
    await pumpHadith(tester);
    expect(find.byKey(const ValueKey('chapter_margin_label')), findsNothing);
    expect(find.byKey(const ValueKey('chapter_title')), findsOneWidget);
  });

  // issue 99: a number the print gives with another hadith's (Bukhari 1544 with 1543)
  testWidgets('a number printed with another, with no text of its own, says so', (tester) async {
    await hadith.update('hadith_text', {'words': ''});
    await hadith.insert('hadith_ref', {'hadith_key': 'muslim:1', 'scheme': 'printed_with', 'value': '1543'});
    await pumpHadith(tester);
    expect(find.text('The print gives this number with 1543, and no text of its own.'), findsOneWidget);
    expect(find.text('Printed with'), findsOneWidget);
  });

  // issue 97: the right number in the header, and what the copy has there
  testWidgets('a corrected number says how it was found and what the copy has', (tester) async {
    await hadith.execute('ALTER TABLE hadith_ref ADD COLUMN note TEXT');
    for (final (scheme, value, note) in [
      ('abd_al_baqi', '2575', 'corrected: the numbers before and after it'),
      ('abd_al_baqi_copy', '4575', "Shamela's copy and the print (p. 4:1993)"),
    ]) {
      await hadith.insert('hadith_ref', {'hadith_key': 'muslim:1', 'scheme': scheme, 'value': value, 'note': note});
    }
    await pumpHadith(tester);
    expect(find.text('Muslim 2575  \u00B7  1 / 1'), findsOneWidget);
    expect(
      find.text(
        "Number corrected to 2575: the numbers before and after it. Shamela's copy and the print (p. 4:1993): 4575.",
      ),
      findsOneWidget,
    );
    expect(find.text("'Abd al-Baqi in Shamela's copy"), findsOneWidget);
  });

  testWidgets('a number as printed has no note', (tester) async {
    await hadith.execute('ALTER TABLE hadith_ref ADD COLUMN note TEXT');
    await hadith.insert('hadith_ref', {
      'hadith_key': 'muslim:1',
      'scheme': 'abd_al_baqi',
      'value': '2576',
      'note': 'as printed',
    });
    await pumpHadith(tester);
    expect(find.text('Muslim 2576  \u00B7  1 / 1'), findsOneWidget);
    expect(find.byKey(const ValueKey('hadith_number_note')), findsNothing);
  });

  testWidgets('the vowels button shows when the vowels are on', (tester) async {
    await pumpHadith(tester);
    double middle(Finder f) => tester.getCenter(f).dy;
    expect(
      middle(find.byIcon(Icons.arrow_back)) - middle(find.text('\u062D\u064E')),
      4,
      reason: 'the letter hangs low in its line, so the line is raised',
    );
    Color? colour() => tester.widget<Text>(find.text('\u062D\u064E')).style?.color;
    final context = tester.element(find.byKey(const ValueKey('hadith_vowels')));
    expect(colour(), Theme.of(context).colorScheme.primary);
    await tester.tap(find.byKey(const ValueKey('hadith_vowels')));
    await settle(tester);
    expect(colour(), isNull);
  });

  testWidgets("the copy's further-chain mark is hidden by default, shown when the reader turns it on (issue 104)", (
    tester,
  ) async {
    // made-up: "m - (2416)" before the first word, and a hadith number inside the text
    await hadith.update('hadith_text', {
      'words': '\u0645\t\t - (\u0662\u0664\u0661\u0666)\t\t\t\n$qalV\t\t. (1333) -\tm\t\t\n$naam\t\t\tm\t\t',
    });
    await pumpHadith(tester);
    expect(find.byKey(const ValueKey('hw_muslim:1#1')), findsNothing);
    expect(find.text('$qalV.', findRichText: true), findsOneWidget);
    expect(find.byKey(const ValueKey('hw_muslim:1#3')), findsOneWidget); // the positions unchanged

    settings.hidePrintMarks = false;
    await settle(tester);
    expect(find.byKey(const ValueKey('hw_muslim:1#1')), findsOneWidget);
    expect(find.text('$qalV. (1333) -', findRichText: true), findsOneWidget);
  });
  // the user, 2026-12-27: the baab, the Arabic, the English, the print and the commentaries, then what is said
  // about the text and the numbers at the bottom
  testWidgets('the English comes before the note on the text, and the numbers come last', (tester) async {
    await hadith.update('hadith_text', {'words': '$qalV\t\t:\tm\t\t$qal\n$naam\t\t\tm\t\t'});
    await hadith.insert('hadith_chapter', {'collection': 'muslim', 'chapter_no': 1, 'title_ar': naam, 'intro_ar': ''});
    await pumpHadith(tester);
    double top(Finder f) => tester.getTopLeft(f).dy;
    final chapter = top(find.byKey(const ValueKey('chapter_title')));
    final arabic = top(find.byKey(const ValueKey('hw_muslim:1#1')));
    final english = top(find.text('He said.'));
    final note = top(find.byKey(const ValueKey('hadith_text_note')));
    final vowels = top(find.byKey(const ValueKey('vowels_note')));
    final numbers = top(find.text('Number in the print'));
    expect(
      chapter < arabic && arabic < english && english < note && note < vowels && vowels < numbers,
      isTrue,
      reason: '$chapter $arabic $english $note $vowels $numbers',
    );
  });

  testWidgets("a collection's list of books has no note on its text: each hadith has it", (tester) async {
    await hadith.execute(
      'CREATE TABLE hadith_book (collection TEXT, book_no INT, number TEXT, title_ar TEXT, title_en TEXT)',
    );
    await hadith.insert('hadith_book', {
      'collection': 'muslim',
      'book_no': 1,
      'number': '1',
      'title_ar': naam,
      'title_en': 'Faith',
    });
    tester.view.physicalSize = const Size(500, 1400);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.reset);
    await tester.pumpWidget(
      SettingsScope(
        settings: settings,
        child: MaterialApp(
          theme: themeFor(Palette.light, Brightness.light),
          home: CollectionScreen(content: content, collection: const HadithCollection('muslim', '', 'Sahih Muslim')),
        ),
      ),
    );
    await settle(tester);
    expect(find.byKey(const ValueKey('book_1')), findsOneWidget);
    expect(find.byKey(const ValueKey('hadith_text_note')), findsNothing);
  });
}
