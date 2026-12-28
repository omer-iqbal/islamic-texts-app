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
  return db;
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

  testWidgets('a hadith with no note shows nothing', (tester) async {
    await pump(tester, 'musnad-ahmad:2', 'musnad-ahmad');
    expect(find.byKey(const ValueKey('editor_notes')), findsNothing);
  });
}
