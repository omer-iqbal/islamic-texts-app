// The reader's own translations: written, with notes and a state, on the Verse screen.
import 'dart:io';

import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:mushaf_study/src/content.dart';
import 'package:mushaf_study/src/edits/label.dart';
import 'package:mushaf_study/src/edits/markers.dart';
import 'package:mushaf_study/src/edits/own.dart';
import 'package:mushaf_study/src/edits/own_editor.dart';
import 'package:mushaf_study/src/edits/overlay.dart';
import 'package:mushaf_study/src/edits/store.dart';
import 'package:mushaf_study/src/hadith.dart';
import 'package:mushaf_study/src/notes/editions.dart';
import 'package:mushaf_study/src/settings.dart';
import 'package:mushaf_study/src/verse.dart';
import 'package:path/path.dart' as p;
import 'package:shared_preferences/shared_preferences.dart';
import 'package:sqflite_common_ffi/sqflite_ffi.dart';

import 'mushaf_choice_test.dart' as base;
import 'notes_test.dart' as notes;

/// The own English translation of 1:2 as a build has it: one note, and its state.
Future<void> addOwn(Database db, {String status = 'needs_look'}) async {
  await db.insert('edition', {'edition_id': 'en.own', 'kind': 'translation', 'language': 'en', 'direction': 'ltr'});
  await db.insert('edition_name', {
    'edition_id': 'en.own',
    'language': 'en',
    'name': 'My translation',
    'author': 'My translation',
  });
  await db.insert('quran_translation_text', {
    'edition_id': 'en.own',
    'surah_no': 1,
    'ayah_no': 2,
    'text': 'mine[^1] too',
  });
  await db.insert('quran_commentary', {
    'edition_id': 'en.own',
    'seq': 1,
    'first_word_id': 3,
    'last_word_id': 4,
    'note_no': '1',
    'text': 'my note',
  });
  await db.execute(
    'CREATE TABLE text_status (edition_id TEXT, at TEXT, note_no TEXT, status TEXT, date TEXT, '
    'PRIMARY KEY (edition_id, at, note_no))',
  );
  await db.insert('text_status', {
    'edition_id': 'en.own',
    'at': '1:2',
    'note_no': '',
    'status': status,
    'date': '2026-12-18',
  });
}

/// A hadith database with Bukhari 1: one English translation, and the reader's own (with a note).
Future<Database> makeHadithDb(String path, Database content) async {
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
    'CREATE TABLE hadith_translation_note (translation_id TEXT, hadith_key TEXT, note_no TEXT, seq INT, text TEXT)',
  );
  await h.insert('hadith', {'key': 'bukhari:1', 'collection': 'bukhari', 'seq': 1, 'book_no': 1, 'chapter_no': 1});
  await h.insert('hadith_ref', {'hadith_key': 'bukhari:1', 'scheme': 'print_number', 'value': '1'});
  for (final (id, who) in [('en.x.bukhari', 'Translator X'), ('en.own.bukhari', 'My translation')]) {
    await h.insert('hadith_translation', {'id': id, 'collection': 'bukhari', 'language': 'en', 'translator': who});
  }
  await h.insert('hadith_translation_text', {
    'translation_id': 'en.x.bukhari',
    'hadith_key': 'bukhari:1',
    'seq': 1,
    'sunnah_number': '1',
    'text': 'Theirs.',
  });
  await h.insert('hadith_translation_text', {
    'translation_id': 'en.own.bukhari',
    'hadith_key': 'bukhari:1',
    'seq': 1,
    'sunnah_number': '',
    'text': 'Mine[^1].',
  });
  await h.insert('hadith_translation_note', {
    'translation_id': 'en.own.bukhari',
    'hadith_key': 'bukhari:1',
    'note_no': '1',
    'seq': 1,
    'text': 'hadith note',
  });
  await content.execute(
    'CREATE TABLE IF NOT EXISTS text_status (edition_id TEXT, at TEXT, note_no TEXT, status TEXT, date TEXT)',
  );
  await content.insert('text_status', {
    'edition_id': 'en.own',
    'at': 'bukhari:1',
    'note_no': '',
    'status': 'needs_look',
    'date': '2026-12-18',
  });
  return h;
}

/// The pencil comes before the words of a "My translation" button, whatever the screen's direction.
void expectPencilFirst(WidgetTester tester, String key) {
  final button = find.byKey(ValueKey(key));
  final icon = find.descendant(of: button, matching: find.byIcon(Icons.edit_outlined));
  final label = find.descendant(of: button, matching: find.textContaining('My translation'));
  expect(tester.getCenter(icon).dx, lessThan(tester.getCenter(label).dx));
}

void main() {
  late Directory dir;
  late Database db;
  late EditsStore store;
  late Settings settings;
  late Content content;

  setUp(() async {
    SharedPreferences.setMockInitialValues({});
    settings = await Settings.load();
    settings.verseTranslations = ['en.b'];
    dir = await Directory.systemTemp.createTemp('edits_own_test');
    db = await notes.makeDb();
    content = await Content.forTest(db, await SharedPreferences.getInstance(), base.surahs);
    store = await EditsStore.open(p.join(dir.path, 'edits.sqlite'), factory: databaseFactoryFfiNoIsolate);
  });
  tearDown(() async {
    Edits.current = Edits.none;
    await store.close();
    await db.close();
    await dir.delete(recursive: true);
  });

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

  Future<void> tapKey(WidgetTester tester, String key) async {
    await tester.ensureVisible(find.byKey(ValueKey(key)));
    await tester.tap(find.byKey(ValueKey(key)));
    await tester.pumpAndSettle();
  }

  Future<Map<String, (String?, String)>> waiting() async => {
    for (final e in await store.waiting()) '${e.kind} ${e.editionId} ${e.place} ${e.part}': (e.text, e.status),
  };

  group('markers', () {
    test('a new marker goes in at the cursor, among the others, and they are drawn 1, 2, 3', () {
      final c = MarkerController.of('one[^4] two', numbered: true);
      c.selection = const TextSelection.collapsed(offset: 3); // after "one", before the marker
      c.insertMarker('new1');
      expect(c.labels, ['new1', '4']);
      expect(c.markedText, 'one[^new1][^4] two');
      expect(c.selection.baseOffset, 4);
      c.selection = const TextSelection.collapsed(offset: -1);
      c.insertMarker('new2');
      expect(c.markedText, 'one[^new1][^4] two[^new2]');
    });
  });

  group('store and overlay', () {
    test('own editions are not in the translation chooser', () async {
      await addOwn(db);
      expect([for (final t in await loadTranslations(db)) t.id], isNot(contains('en.own')));
    });

    test('the same text and state as the app\'s is no edit; a new state alone is', () async {
      await store.saveOwn(translationKind, 'en.own', '1:2', base: 'a', text: 'a', baseStatus: 'draft', status: 'draft');
      expect(await store.waiting(), isEmpty);
      await store.saveOwn(translationKind, 'en.own', '1:2', base: 'a', text: 'a', baseStatus: 'draft');
      expect((await store.waiting()).single.status, 'complete');
      await store.saveOwn(noteKind, 'en.own', '1:2', part: '3', base: null, text: '');
      expect((await store.waiting()).length, 1, reason: 'a note added and removed before it was sent is nothing');
    });

    test('at start, own edits a build has are cleared; one whose state differs stays', () async {
      await addOwn(db);
      await store.saveOwn(translationKind, 'en.own', '1:2', base: 'old', text: 'mine[^1] too', status: 'needs_look');
      await store.saveOwn(noteKind, 'en.own', '1:2', part: '1', base: null, text: 'my note');
      await store.saveOwn(
        noteKind,
        'en.own',
        '1:2',
        part: '2',
        base: 'gone',
        text: '',
      ); // removed, and the build has none
      await store.saveOwn(translationKind, 'en.own', '1:1', base: null, text: 'not yet');
      await Edits.open(db, store);
      expect(await waiting(), {'quran_translation en.own 1:1 ': ('not yet', 'complete')});
    });

    test('a new state of the same text stays until the build has that state', () async {
      await addOwn(db); // needs_look
      await store.saveOwn(
        translationKind,
        'en.own',
        '1:2',
        base: 'mine[^1] too',
        text: 'mine[^1] too',
        baseStatus: 'needs_look',
      );
      await Edits.open(db, store);
      expect(await waiting(), {'quran_translation en.own 1:2 ': ('mine[^1] too', 'complete')});
    });

    test('the shown text is the app\'s with the waiting edits over it', () async {
      await addOwn(db);
      await store.saveOwn(noteKind, 'en.own', '1:2', part: '1', base: 'my note', text: '');
      await store.saveOwn(noteKind, 'en.own', '1:2', part: '2', base: null, text: 'second');
      await store.saveOwn(translationKind, 'en.own', '1:2', base: 'x', text: 'mine[^2]', status: 'draft');
      Edits.current = await Edits.open(db, store);
      final shown = ownShown(const OwnPlace.quran(1, 2), 'en.own', await loadOwnQuran(db, 'en.own', 1, 2));
      expect((shown.text, shown.status), ('mine[^2]', 'draft'));
      expect(shown.notes, {'2': 'second'});
    });
  });

  group('Verse screen', () {
    testWidgets('without an edits store there is nothing to write', (tester) async {
      await pumpVerse(tester, 1, 2);
      expect(find.byKey(const ValueKey('own_write_en.own')), findsNothing);
    });

    testWidgets('the pencil comes before the words on the Verse screen too', (tester) async {
      Edits.current = await Edits.open(db, store);
      await pumpVerse(tester, 1, 2);
      expectPencilFirst(tester, 'own_write_ur.own');
    });

    testWidgets('a new translation with two notes and a state, shown at once under the others', (tester) async {
      Edits.current = await Edits.open(db, store);
      await pumpVerse(tester, 1, 2);
      await tapKey(tester, 'own_write_en.own');
      expect(find.byType(OwnEditorScreen), findsOneWidget);
      final field = find.byKey(const ValueKey('own_editor_text'));
      await tester.enterText(field, 'first second');
      final c = tester.widget<TextField>(field).controller!;
      c.selection = const TextSelection.collapsed(offset: 5);
      await tapKey(tester, 'own_add_note');
      c.selection = TextSelection.collapsed(offset: c.text.length);
      await tapKey(tester, 'own_add_note');
      await tester.enterText(find.byKey(const ValueKey('own_editor_note_1')), 'note one');
      await tester.enterText(find.byKey(const ValueKey('own_editor_note_2')), ' note two\n');
      await tapKey(tester, 'own_status_needs_look');
      await tapKey(tester, 'own_editor_save');
      expect(find.byType(OwnEditorScreen), findsNothing);
      expect(await waiting(), {
        'quran_translation en.own 1:2 ': ('first[^1] second[^2]', 'needs_look'),
        'quran_note en.own 1:2 1': ('note one', 'complete'),
        'quran_note en.own 1:2 2': ('note two', 'complete'),
      });
      expect(find.text('My translation · English'), findsOneWidget);
      expect(find.text('Needs another look'), findsOneWidget);
      expect(find.byKey(const ValueKey('own_write_en.own')), findsNothing);
      expect(find.byKey(const ValueKey('own_write_ur.own')), findsOneWidget, reason: 'Urdu has none yet');
      await tapKey(tester, 'note_en.own_0:0_2');
      expect(find.text('note two'), findsOneWidget);
    });

    testWidgets('a deleted marker takes its note; the others are numbered again', (tester) async {
      await addOwn(db);
      await store.saveOwn(noteKind, 'en.own', '1:2', part: '2', base: null, text: 'second');
      await store.saveOwn(
        translationKind,
        'en.own',
        '1:2',
        base: 'mine[^1] too',
        text: 'mine[^1] too[^2]',
        status: 'needs_look',
      );
      Edits.current = await Edits.open(db, store);
      await pumpVerse(tester, 1, 2);
      expect(find.text('Needs another look'), findsOneWidget);
      await tapKey(tester, 'own_menu_en.own');
      await tester.tap(find.text('Edit my translation'));
      await tester.pumpAndSettle();
      final field = find.byKey(const ValueKey('own_editor_text'));
      final c = tester.widget<TextField>(field).controller!;
      expect(c.text, 'mine$markerPlaceholder too$markerPlaceholder');
      await tester.enterText(field, 'mine too$markerPlaceholder'); // the first marker deleted
      await tester.pumpAndSettle();
      expect(find.byKey(const ValueKey('own_editor_note_2')), findsNothing);
      await tapKey(tester, 'own_status_complete');
      await tapKey(tester, 'own_editor_save');
      expect(await waiting(), {
        'quran_translation en.own 1:2 ': ('mine too[^1]', 'complete'),
        'quran_note en.own 1:2 1': ('second', 'complete'),
      });
      expect(find.text('Complete'), findsOneWidget);
    });

    testWidgets('a note left empty is refused with the reason', (tester) async {
      Edits.current = await Edits.open(db, store);
      await pumpVerse(tester, 1, 2);
      await tapKey(tester, 'own_write_en.own');
      await tester.enterText(find.byKey(const ValueKey('own_editor_text')), 'text');
      await tapKey(tester, 'own_add_note');
      await tapKey(tester, 'own_editor_save');
      expect(find.text('Write note 1, or delete its marker.'), findsOneWidget);
      expect(await store.waiting(), isEmpty);
    });

    testWidgets('leaving with changes asks first; discarded, nothing is saved', (tester) async {
      Edits.current = await Edits.open(db, store);
      await pumpVerse(tester, 1, 2);
      await tapKey(tester, 'own_write_ur.own');
      await tester.enterText(find.byKey(const ValueKey('own_editor_text')), 'text');
      await tester.pumpAndSettle();
      await tester.pageBack();
      await tester.pumpAndSettle();
      expect(find.text('Discard your changes?'), findsOneWidget);
      await tapKey(tester, 'own_discard');
      expect(find.byType(OwnEditorScreen), findsNothing);
      expect(await store.waiting(), isEmpty);
    });

    testWidgets('deleted, the translation and its notes go; the button is back', (tester) async {
      await addOwn(db);
      Edits.current = await Edits.open(db, store);
      await pumpVerse(tester, 1, 2);
      await tapKey(tester, 'own_menu_en.own');
      await tester.tap(find.text('Delete my translation'));
      await tester.pumpAndSettle();
      await tapKey(tester, 'own_delete_confirm');
      expect(await waiting(), {
        'quran_translation en.own 1:2 ': ('', 'complete'),
        'quran_note en.own 1:2 1': ('', 'complete'),
      });
      expect(find.text('My translation · English'), findsNothing);
      expect(find.byKey(const ValueKey('own_write_en.own')), findsOneWidget);
    });
  });

  group('Hadith screen', () {
    late Database hadith;
    setUp(() async {
      hadith = await makeHadithDb(p.join(dir.path, 'hadith.sqlite'), db);
      content = await Content.forTest(db, await SharedPreferences.getInstance(), base.surahs, hadith: hadith);
    });
    tearDown(() => hadith.close());

    Future<void> pumpHadith(WidgetTester tester) async {
      tester.view.physicalSize = const Size(500, 1400);
      tester.view.devicePixelRatio = 1;
      addTearDown(tester.view.reset);
      await tester.pumpWidget(
        SettingsScope(
          settings: settings,
          child: MaterialApp(
            theme: themeFor(Palette.light, Brightness.light),
            builder: (context, child) => Directionality(textDirection: TextDirection.rtl, child: child!),
            home: HadithScreen(
              content: content,
              collection: const HadithCollection('bukhari', '', 'Sahih al-Bukhari'),
              book: const HadithBook(1, '1', '', 'Revelation', 1, '1', '1'),
              keys: const ['bukhari:1'],
              index: 0,
            ),
          ),
        ),
      );
      // The hadith database is a file: its reads finish in real time, not on the test's clock.
      for (var i = 0; i < 5; i++) {
        await tester.runAsync(() => Future<void>.delayed(const Duration(milliseconds: 20)));
        await tester.pumpAndSettle();
      }
    }

    testWidgets('my translation is under the English ones, not among them, with its state and notes', (tester) async {
      Edits.current = await Edits.open(db, store);
      await pumpHadith(tester);
      expect(find.text('Theirs.'), findsOneWidget);
      expect(find.textContaining('My translation · sunnah.com'), findsNothing);
      expect(find.text('My translation · English'), findsOneWidget);
      expect(find.text('Needs another look'), findsOneWidget);
      await tapKey(tester, 'note_en.own_0:0_1');
      expect(find.text('hadith note'), findsOneWidget);
      expect(find.text('Note 1  ·  al-Bukhari 1'), findsOneWidget);
    });

    testWidgets('the pencil comes before the words on the Hadith screen', (tester) async {
      Edits.current = await Edits.open(db, store);
      await pumpHadith(tester);
      expectPencilFirst(tester, 'own_write_ur.own');
    });

    testWidgets('an Urdu translation of a hadith is saved under its key', (tester) async {
      Edits.current = await Edits.open(db, store);
      await pumpHadith(tester);
      await tapKey(tester, 'own_write_ur.own');
      await tester.enterText(find.byKey(const ValueKey('own_editor_text')), 'urdu text');
      await tapKey(tester, 'own_editor_save');
      expect(await waiting(), {'hadith_translation ur.own bukhari:1 ': ('urdu text', 'draft')});
      expect(find.text('My translation · Urdu'), findsOneWidget);
      expect(find.text('Draft'), findsOneWidget);
    });

    testWidgets('own hadith edits the build has are cleared when the hadith screen opens', (tester) async {
      await store.saveOwn(
        hadithTranslationKind,
        'en.own',
        'bukhari:1',
        base: null,
        text: 'Mine[^1].',
        status: 'needs_look',
      );
      await store.saveOwn(hadithNoteKind, 'en.own', 'bukhari:1', part: '1', base: null, text: 'hadith note');
      await store.saveOwn(hadithNoteKind, 'en.own', 'bukhari:1', part: '2', base: null, text: 'not yet');
      Edits.current = await Edits.open(db, store);
      expect((await store.waiting()).length, 3, reason: 'at start, only the Quran\'s are cleared');
      await pumpHadith(tester);
      expect(await waiting(), {'hadith_note en.own bukhari:1 2': ('not yet', 'complete')});
      expect(find.byType(PassageHeader), findsNothing, reason: 'hadith passages have no source-text menu yet');
    });
  });
}
