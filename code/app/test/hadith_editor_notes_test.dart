// The editor's notes a hadith cites (issue 100): Musnad Ahmad's footnotes, a footnote running on to the next page
// shown as one, and al-Darimi's grading line. Made-up text.
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:mushaf_study/src/hadith_editor_notes.dart';
import 'package:mushaf_study/src/settings.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:sqflite_common_ffi/sqflite_ffi.dart';

const one = '\u0661', qal = '\u0642\u0627\u0644', an = '\u0639\u0646', sahih = '\u0635\u062d\u064a\u062d';

Future<Database> notesDb() async {
  final db = await databaseFactoryFfiNoIsolate.openDatabase(inMemoryDatabasePath);
  await db.execute(
    'CREATE TABLE hadith_editor_note (hadith_key TEXT, seq INTEGER, page TEXT, mark TEXT, text TEXT, '
    'PRIMARY KEY (hadith_key, seq))',
  );
  await db.insert('hadith_editor_note', {
    'hadith_key': 'musnad-ahmad:1',
    'seq': 1,
    'page': '2:5',
    'mark': '1',
    'text': '($one) $qal =\n= $an',
  });
  await db.insert('hadith_editor_note', {
    'hadith_key': 'sunan-darimi:1',
    'seq': 1,
    'page': null,
    'mark': '',
    'text': sahih,
  });
  await addHeadings(db);
  return db;
}

const two = '\u0662', kitab = '\u0643\u062a\u0627\u0628', bab = '\u0628\u0627\u0628';

/// The headings' notes: book 1's heading cites note 1 of 3:4, chapter 7's heading note 2; hadith 5 is the first
/// under both, hadith 6 the second.
Future<void> addHeadings(Database db) async {
  await db.execute('CREATE TABLE hadith (key TEXT, collection TEXT, book_no INT, chapter_no INT, seq INT)');
  await db.execute('CREATE TABLE hadith_book (collection TEXT, book_no INT, title_ar TEXT)');
  await db.execute('CREATE TABLE hadith_chapter (collection TEXT, chapter_no INT, title_ar TEXT)');
  await db.execute(
    'CREATE TABLE hadith_heading_note (collection TEXT, kind TEXT, number INT, seq INT, page TEXT, mark TEXT, '
    'text TEXT)',
  );
  for (final (key, seq) in [('musnad-ahmad:5', 5), ('musnad-ahmad:6', 6)]) {
    await db.insert('hadith', {'key': key, 'collection': 'musnad-ahmad', 'book_no': 1, 'chapter_no': 7, 'seq': seq});
  }
  await db.insert('hadith_book', {'collection': 'musnad-ahmad', 'book_no': 1, 'title_ar': '$kitab ($one)'});
  await db.insert('hadith_chapter', {'collection': 'musnad-ahmad', 'chapter_no': 7, 'title_ar': '$bab ($two)'});
  for (final (kind, number, mark, text) in [('book', 1, '1', '($one) $qal'), ('chapter', 7, '2', '($two) $an')]) {
    await db.insert('hadith_heading_note', {
      'collection': 'musnad-ahmad',
      'kind': kind,
      'number': number,
      'seq': 1,
      'page': '3:4',
      'mark': mark,
      'text': text,
    });
  }
}

void main() {
  late Settings settings;
  late Database db;
  setUp(() async {
    SharedPreferences.setMockInitialValues({});
    settings = await Settings.load();
  });
  setUpAll(() async => db = await notesDb());

  test('a footnote running on to the next page is shown as one; the stored note keeps its signs', () {
    expect(editorNoteShown('($one) $qal =\n= $an'), '($one) $qal $an');
    expect(editorNoteShown('$qal\n$an'), '$qal\n$an');
    expect(editorNotesHeading('sunan-darimi'), "The editor's grading (Husayn Asad)");
  });

  test('the notes of a hadith, in order; none for another', () async {
    expect((await editorNotesOf(db, 'musnad-ahmad:1')).single.page, '2:5');
    expect(await editorNotesOf(db, 'musnad-ahmad:2'), isEmpty);
  });

  Future<void> pump(WidgetTester tester, String key, String collection) async {
    await tester.pumpWidget(
      SettingsScope(
        settings: settings,
        child: MaterialApp(
          theme: themeFor(Palette.light, Brightness.light),
          home: Scaffold(
            body: EditorNotesSection(db: Future.value(db), hadithKey: key, collection: collection),
          ),
        ),
      ),
    );
    for (var i = 0; i < 3; i++) {
      await tester.runAsync(() => Future<void>.delayed(const Duration(milliseconds: 20)));
      await tester.pumpAndSettle();
    }
  }

  testWidgets("Ahmad: the footnote with its page and mark", (tester) async {
    await pump(tester, 'musnad-ahmad:1', 'musnad-ahmad');
    expect(find.text("The editors' notes (al-Risala print)"), findsOneWidget);
    expect(find.text('Vol. 2, p. 5, note 1'), findsOneWidget);
    expect(find.textContaining('$qal $an', findRichText: true), findsOneWidget);
  });

  testWidgets('al-Darimi: the grading, with no page or mark', (tester) async {
    await pump(tester, 'sunan-darimi:1', 'sunan-darimi');
    expect(find.text("The editor's grading (Husayn Asad)"), findsOneWidget);
    expect(find.textContaining(sahih, findRichText: true), findsOneWidget);
    expect(find.byKey(const ValueKey('editor_note_label_0')), findsNothing);
  });

  test("the notes of the headings a hadith is the first under: the book's, then the chapter's", () async {
    final notes = await headingNotesOf(db, 'musnad-ahmad:5');
    expect(
      [for (final n in notes) (n.kind, n.heading, n.note.page, n.note.mark)],
      [('book', '$kitab ($one)', '3:4', '1'), ('chapter', '$bab ($two)', '3:4', '2')],
    );
    expect(await headingNotesOf(db, 'musnad-ahmad:6'), isEmpty); // not the first under them
    expect(await headingNotesOf(db, 'musnad-ahmad:1'), isEmpty); // under no heading with a note
  });

  testWidgets("the first hadith under a heading shows its notes, the book's with the book's heading", (tester) async {
    await tester.pumpWidget(
      SettingsScope(
        settings: settings,
        child: MaterialApp(
          theme: themeFor(Palette.light, Brightness.light),
          home: Scaffold(
            body: EditorNotesSection(db: Future.value(db), hadithKey: 'musnad-ahmad:5', collection: 'musnad-ahmad'),
          ),
        ),
      ),
    );
    for (var i = 0; i < 3; i++) {
      await tester.runAsync(() => Future<void>.delayed(const Duration(milliseconds: 20)));
      await tester.pumpAndSettle();
    }
    expect(find.text("Vol. 3, p. 4, note 1, on the book's heading"), findsOneWidget);
    expect(find.text("Vol. 3, p. 4, note 2, on the chapter's heading"), findsOneWidget);
    // the book's heading, its mark raised; the chapter's heading is at the top of the hadith page already
    expect(find.byKey(const ValueKey('heading_note_heading_0')), findsOneWidget);
    expect(find.byKey(const ValueKey('heading_note_heading_1')), findsNothing);
    expect(find.byKey(const ValueKey('heading_mark_($one)')), findsOneWidget);
    expect(find.textContaining(qal, findRichText: true), findsWidgets);
    // a short Arabic line starts at the right edge, as on the phone it did not (2026-12-30): every line is
    // as wide as the section, the Arabic right to left
    final section = tester.getRect(find.byKey(const ValueKey('editor_notes')));
    final heading = find.byKey(const ValueKey('heading_note_heading_0'));
    expect(tester.getRect(heading).right, section.right);
    expect(tester.getRect(heading).width, section.width);
    expect(tester.widget<Text>(heading).textDirection, TextDirection.rtl);
  });

  testWidgets('a heading draws the marks it cites raised in the system font, and no other', (tester) async {
    const style = TextStyle(fontSize: 20);
    final span = headingSpan('$bab ($one) $qal ($two)', ['1'], style);
    await tester.pumpWidget(
      MaterialApp(
        home: Scaffold(body: Text.rich(span, textDirection: TextDirection.rtl)),
      ),
    );
    final mark = tester.widget<Text>(find.byKey(const ValueKey('heading_mark_($one)')));
    expect(mark.style?.fontFamily, isNull); // not Hafs, which draws the digit as an ayah ornament
    expect(mark.style!.fontSize, lessThan(20));
    expect(find.byKey(const ValueKey('heading_mark_($two)')), findsNothing); // not cited: left as text
    expect(headingSpan('$bab ($one)', const [], style).toPlainText(), '$bab ($one)');
  });

  testWidgets('a hadith with no note shows nothing', (tester) async {
    await pump(tester, 'musnad-ahmad:2', 'musnad-ahmad');
    expect(find.byKey(const ValueKey('editor_notes')), findsNothing);
  });
}
