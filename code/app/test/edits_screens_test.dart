import 'dart:io';

import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:mushaf_study/src/content.dart';
import 'package:mushaf_study/src/edits/editor.dart';
import 'package:mushaf_study/src/edits/label.dart';
import 'package:mushaf_study/src/edits/overlay.dart';
import 'package:mushaf_study/src/edits/store.dart';
import 'package:mushaf_study/src/notes/editions.dart';
import 'package:mushaf_study/src/settings.dart';
import 'package:mushaf_study/src/verse.dart';
import 'package:mushaf_study/src/words/word_tags.dart';
import 'package:path/path.dart' as p;
import 'package:shared_preferences/shared_preferences.dart';
import 'package:sqflite_common_ffi/sqflite_ffi.dart';

import 'mushaf_choice_test.dart' as base;
import 'notes_test.dart' as notes;

const tr = translationKind;

Future<void> addVerification(Database db, List<(String, int, int, String, String)> rows) async {
  await db.execute(
    'CREATE TABLE IF NOT EXISTS verification (edition_id TEXT, surah_no INT, ayah_no INT, note_no TEXT, '
    'print TEXT, verifier TEXT, verified_at TEXT)',
  );
  await db.execute('CREATE TABLE IF NOT EXISTS person (person_id TEXT PRIMARY KEY, name TEXT)');
  await db.insert('person', {'person_id': 'tester', 'name': 'A Tester'}, conflictAlgorithm: ConflictAlgorithm.ignore);
  for (final (e, s, a, no, pr) in rows) {
    await db.insert('verification', {
      'edition_id': e,
      'surah_no': s,
      'ayah_no': a,
      'note_no': no,
      'print': pr,
      'verifier': 'tester',
      'verified_at': '2026-12-01T09:30:00Z',
    });
  }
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
    dir = await Directory.systemTemp.createTemp('edits_screens_test');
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

  group('overlay', () {
    test('a waiting edit is shown over the app text; its state is the badge', () async {
      await addVerification(db, [('en.b', 2, 1, '', 'Print B')]);
      await store.save(tr, 'en.b', '1:1', base: 'bee 1:1', text: 'bee one');
      await store.save(noteKind, 'en.a1', '1:2', part: '1', base: 'note of 1:2', text: 'note of 1:2!');
      final e = await Edits.open(db, store);
      expect(e.translation('en.b', 1, 1, 'bee 1:1'), 'bee one');
      expect(e.translation('en.b', 2, 1, 'bee 2:1'), 'bee 2:1');
      expect(e.note('en.a1', 1, 2, '1', 'note of 1:2'), 'note of 1:2!');
      expect((e.state(tr, 'en.b', 1, 1).edited, e.state(tr, 'en.b', 1, 1).verified), (true, null));
      expect(e.state(tr, 'en.b', 2, 1).verified!.print, 'Print B');
      expect(
        (e.state(tr, 'en.b', 2, 1).verified!.by, e.state(tr, 'en.b', 2, 1).verified!.date),
        ('A Tester', '2026-12-01'),
      );
      final n = e.state(noteKind, 'en.a1', 1, 2, '1');
      expect((n.edited, n.verified), (true, null), reason: 'a note is verified with its verse');
      expect(e.state(tr, 'en.a1', 1, 1), same(PassageState.none));
    });

    test('a correction of a verified passage is not verified until verified again', () async {
      await addVerification(db, [('en.b', 1, 1, '', 'Print B')]);
      await store.save(tr, 'en.b', '1:1', base: 'bee 1:1', text: 'bee one');
      final e = await Edits.open(db, store);
      expect(e.state(tr, 'en.b', 1, 1).verified, isNull);
    });

    test('at start, edits the app text now has are cleared, the others stay', () async {
      await addVerification(db, [('en.b', 2, 1, '', 'Print B')]);
      await store.setVerifier(const Verifier('tester', 'A Tester'));
      await store.save(tr, 'en.b', '1:1', base: 'bee one', text: 'bee 1:1'); // the build has it
      await store.save(tr, 'en.b', '2:1', base: 'bee 2:1', text: null, verified: true, print: 'Print B'); // has it
      await store.save(tr, 'en.a2', '1:1', base: 'uno', text: null, verified: true, print: 'Print X'); // not yet
      await store.save(tr, 'en.a2', '1:2', base: 'due[^1]', text: 'due![^1]'); // not yet
      await store.setVerifier(const Verifier('other', 'Another'));
      await store.save(tr, 'en.a1', '2:1', base: 'four[^1]', text: null, verified: true, print: 'Print B');
      await addVerification(db, [('en.a1', 2, 1, '', 'Print B')]); // by tester, not by other: not yet
      await Edits.open(db, store);
      expect([for (final x in await store.waiting()) x.place], ['1:1', '1:2', '2:1']);
      expect([for (final x in await store.waiting()) x.editionId], ['en.a2', 'en.a2', 'en.a1']);
    });

    test('each save copies the store for the computer; a failed copy is reported, not thrown', () async {
      final out = p.join(dir.path, 'Download');
      final e = await Edits.open(db, store, exportDir: out);
      await e.save(tr, 'en.b', 1, 1, base: 'bee 1:1', text: 'bee one');
      expect(File(p.join(out, 'edits.sqlite')).existsSync(), isTrue);
      expect(e.exportError, isNull);
      File(p.join(dir.path, 'blocked')).writeAsStringSync('a file, not a folder');
      final bad = await Edits.open(db, store, exportDir: p.join(dir.path, 'blocked', 'x'));
      await bad.save(tr, 'en.b', 2, 1, base: 'bee 2:1', text: 'bee two');
      expect(bad.exportError, isNotNull);
      expect((await store.waiting()).length, 2, reason: 'the save itself stands');
    });

    test('a translation whose every ayah is verified says so in its name', () async {
      await addVerification(db, [('en.b', 1, 1, '', 'P'), ('en.b', 2, 1, '', 'P'), ('en.b', 2, 1, '', 'Q')]);
      await addVerification(db, [('en.a2', 1, 1, '', 'P')]);
      expect(await fullyVerified(db), {'en.b'});
      expect([for (final t in await loadTranslations(db)) t.translator], contains('Author B (verified)'));
    });

    test('what a data/text/ file cannot hold is named', () {
      expect(textProblem('One.\nTwo.'), isNull);
      for (final bad in ['', ' ', 'One.\n\nTwo.', 'One. ', ' One.', 'One.\n## 1:2', 'One.\n[^5]: note']) {
        expect(textProblem(bad), isNotNull, reason: bad);
      }
      // A translation's line break is the print's line: one empty line starts a paragraph (the user, 2026-12-31).
      expect(textProblem('One,\ntwo.\n\nThree.', paragraphs: true), isNull);
      for (final bad in ['One.\n\n\nTwo.', '\nOne.', 'One.\n', 'One.\n\n', 'One.\n\\\nTwo.', 'One.\n \nTwo.']) {
        expect(textProblem(bad, paragraphs: true), isNotNull, reason: bad);
      }
    });
  });

  group('screens', () {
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

    Future<void> menu(WidgetTester tester, String key, String item) async {
      await tester.tap(find.byKey(ValueKey('passage_menu_$key')));
      await tester.pumpAndSettle();
      await tester.tap(find.text(item));
      await tester.pumpAndSettle();
    }

    testWidgets('a note marker follows its word, with no gap before the number', (tester) async {
      settings.verseTranslations = ['en.a1'];
      await pumpVerse(tester, 1, 2);
      final box = tester.getRect(find.byKey(const ValueKey('note_en.a1_1:2_1')));
      final number = tester.getRect(
        find.descendant(of: find.byKey(const ValueKey('note_en.a1_1:2_1')), matching: find.text('1')),
      );
      final fontSize = box.height / 1.4;
      expect(number.left - box.left, lessThanOrEqualTo(fontSize * 0.1));
    });

    testWidgets('the menu sits beside the first line, its dots at the right edge of the text', (tester) async {
      Edits.current = await Edits.open(db, store);
      settings.verseTranslations = ['en.b'];
      await pumpVerse(tester, 1, 1);
      final header = tester.getRect(find.byType(PassageHeader));
      final icon = tester.getRect(find.byIcon(Icons.more_vert));
      // The glyph's dots are 9 points inside its right side.
      expect(icon.right - 9, closeTo(header.right, 1));
      expect(icon.center.dy - header.top, lessThan(12));
    });

    testWidgets('Settings shows who verifies; the name can change, the id cannot', (tester) async {
      await tester.pumpWidget(await base.app(settings, const SettingsScreen()));
      expect(find.byKey(const ValueKey('verifier_tile')), findsNothing, reason: 'no edits store');
      Edits.current = await Edits.open(db, store);
      await tester.pumpWidget(await base.app(settings, const SettingsScreen()));
      await tester.scrollUntilVisible(find.byKey(const ValueKey('verifier_tile')), 200);
      expect(find.text('Asked at your first verification'), findsOneWidget);
      await Edits.current.setVerifier(const Verifier('tester', 'A Tester'));
      await tester.pump();
      expect(find.text('A Tester (tester)'), findsOneWidget);
      await tester.tap(find.byKey(const ValueKey('verifier_tile')));
      await tester.pumpAndSettle();
      expect(tester.widget<TextField>(find.byKey(const ValueKey('verifier_id'))).enabled, isFalse);
      await tester.enterText(find.byKey(const ValueKey('verifier_name')), 'A. Tester');
      await tester.tap(find.byKey(const ValueKey('verifier_ok')));
      await tester.pumpAndSettle();
      expect(find.text('A. Tester (tester)'), findsOneWidget);
      expect((await store.verifier())!.name, 'A. Tester');
    });

    testWidgets('Settings turns colouring matched words on and off', (tester) async {
      await tester.pumpWidget(await base.app(settings, const SettingsScreen()));
      await tester.scrollUntilVisible(find.byKey(const ValueKey('colour_words')), 200);
      await tester.ensureVisible(find.byKey(const ValueKey('colour_words'))); // built is not yet on screen
      await tester.pumpAndSettle();
      expect(settings.colourWords, isFalse);
      await tester.tap(find.byKey(const ValueKey('colour_words')));
      await tester.pumpAndSettle();
      expect(settings.colourWords, isTrue);
    });

    testWidgets('without an edits store there is no menu', (tester) async {
      settings.verseTranslations = ['en.b'];
      await pumpVerse(tester, 1, 1);
      expect(find.byIcon(Icons.more_vert), findsNothing);
      expect(find.text('Verified'), findsNothing);
    });

    testWidgets('one tap verifies; who verifies and the printed copy are asked once, then shown on the badge', (
      tester,
    ) async {
      Edits.current = await Edits.open(db, store);
      settings.verseTranslations = ['en.b'];
      await pumpVerse(tester, 1, 1);
      await menu(tester, '${tr}_en.b_1:1_', 'Verified against the print');
      // Who verifies: the id is suggested from the name.
      await tester.enterText(find.byKey(const ValueKey('verifier_name')), 'Tester Person');
      await tester.pump();
      expect(tester.widget<TextField>(find.byKey(const ValueKey('verifier_id'))).controller!.text, 'tester');
      await tester.tap(find.byKey(const ValueKey('verifier_ok')));
      await tester.pumpAndSettle();
      expect((await store.verifier())!.name, 'Tester Person');
      await tester.enterText(find.byKey(const ValueKey('print_field')), 'Publisher B, 1999');
      await tester.tap(find.text('OK'));
      await tester.pumpAndSettle();
      expect(find.text('Verified'), findsOneWidget);
      expect((await store.waiting()).single.print, 'Publisher B, 1999');
      await tester.tap(find.byKey(const ValueKey('verified_badge')));
      await tester.pump();
      expect(find.textContaining('Verified by Tester Person against Publisher B, 1999'), findsOneWidget);
      expect((await store.waiting()).single.verifier, 'tester');
      // The next ayah: no question, the same copy.
      await tester.pumpWidget(const SizedBox());
      await pumpVerse(tester, 2, 1);
      await menu(tester, '${tr}_en.b_2:1_', 'Verified against the print');
      expect(find.byKey(const ValueKey('print_field')), findsNothing);
      expect(find.byKey(const ValueKey('verifier_name')), findsNothing);
      expect((await store.waiting()).map((e) => e.print).toSet(), {'Publisher B, 1999'});
      await menu(tester, '${tr}_en.b_2:1_', 'Not verified');
      expect((await store.waiting()).map((e) => e.place), ['1:1']);
    });

    testWidgets('a correction is shown at once, marked Edited, and can be undone', (tester) async {
      Edits.current = await Edits.open(db, store);
      settings.verseTranslations = ['en.a1'];
      await pumpVerse(tester, 1, 2);
      await menu(tester, '${tr}_en.a1_1:2_', 'Edit the text');
      expect(find.byType(EditorScreen), findsOneWidget);
      await tester.enterText(find.byKey(const ValueKey('editor_piece_0')), 'three corrected￼');
      await tester.tap(find.byKey(const ValueKey('editor_save')));
      await tester.pumpAndSettle();
      expect(find.byType(EditorScreen), findsNothing);
      expect((await store.waiting()).single.text, 'three corrected[^1]');
      expect(find.text('Edited'), findsOneWidget);
      // The word before a number is in the number's box, so that no line parts them (issue 87).
      expect(find.textContaining('corrected'), findsOneWidget);
      expect(find.byKey(const ValueKey('note_en.a1_1:2_1')), findsOneWidget, reason: 'the marker stays');
      await menu(tester, '${tr}_en.a1_1:2_', 'Undo my correction');
      expect(find.textContaining('corrected'), findsNothing);
      expect(find.textContaining('three'), findsOneWidget);
      expect(await store.waiting(), isEmpty);
    });

    testWidgets('word-matching tags are never shown; with the setting, matched words take their colour', (
      tester,
    ) async {
      await db.update('quran_translation_text', {
        'text': '<w n="1">bee</w> <added>is</added> <w n="2">1:1</w>',
      }, where: "edition_id = 'en.b' AND surah_no = 1 AND ayah_no = 1");
      settings.verseTranslations = ['en.b'];
      await pumpVerse(tester, 1, 1);
      expect(find.text('bee is 1:1'), findsOneWidget);
      expect(find.textContaining('<'), findsNothing);
      Color? arabic(int n) => tester
          .widget<Text>(find.descendant(of: find.byKey(ValueKey('vw_1:1:$n')), matching: find.byType(Text)))
          .style
          ?.color;
      final ink = arabic(1);
      settings.colourWords = true;
      await tester.pumpAndSettle();
      expect(find.text('bee is 1:1'), findsOneWidget);
      final colours = <String, Color?>{};
      tester.widget<Text>(find.text('bee is 1:1')).textSpan!.visitChildren((s) {
        if (s is TextSpan && s.text != null) colours[s.text!] = s.style?.color;
        return true;
      });
      expect(colours, {'bee': wordColour(1, Brightness.light), ' is ': null, '1:1': wordColour(2, Brightness.light)});
      expect(arabic(1), wordColour(1, Brightness.light));
      expect(
        arabic(2),
        isNot(wordColour(2, Brightness.light)),
        reason: "the test's 1:1 has one word and its end marker",
      );
      settings.colourWords = false;
      await tester.pumpAndSettle();
      expect(arabic(1), ink);
    });

    testWidgets('the editor shows the text without its tags and keeps them on save', (tester) async {
      Edits.current = await Edits.open(db, store);
      const tagged = '<w n="1">bee</w> <w n="2">1:1</w>';
      await db.update('quran_translation_text', {
        'text': tagged,
      }, where: "edition_id = 'en.b' AND surah_no = 1 AND ayah_no = 1");
      settings.verseTranslations = ['en.b'];
      await pumpVerse(tester, 1, 1);
      await menu(tester, '${tr}_en.b_1:1_', 'Edit the text');
      final field = tester.widget<TextField>(find.byKey(const ValueKey('editor_piece_0')));
      expect(field.controller!.text, 'bee 1:1');
      await tester.enterText(find.byKey(const ValueKey('editor_piece_0')), 'bees 1:1');
      await tester.tap(find.byKey(const ValueKey('editor_save')));
      await tester.pumpAndSettle();
      final e = (await store.waiting()).single;
      expect((e.baseText, e.text), (tagged, '<w n="1">bees</w> <w n="2">1:1</w>'));
      expect(find.text('bees 1:1'), findsOneWidget);
      await menu(tester, '${tr}_en.b_1:1_', 'Edit the text');
      await tester.enterText(find.byKey(const ValueKey('editor_piece_0')), 'bees < 1:1');
      await tester.tap(find.byKey(const ValueKey('editor_save')));
      await tester.pumpAndSettle();
      expect(find.byKey(const ValueKey('editor_problem')), findsOneWidget, reason: 'a typed < would start a tag');
    });

    testWidgets('Match words: tap an Arabic word, then its words; saved with tags, still verified', (tester) async {
      await addVerification(db, [('en.b', 1, 1, '', 'Print B')]);
      Edits.current = await Edits.open(db, store);
      settings.verseTranslations = ['en.b'];
      await pumpVerse(tester, 1, 1);
      await menu(tester, '${tr}_en.b_1:1_', 'Match words');
      expect(find.text('0 of 1 Arabic words matched'), findsOneWidget);
      await tester.tap(find.byKey(const ValueKey('match_ar_1')));
      await tester.pump();
      await tester.tap(find.byKey(const ValueKey('match_en_0'))); // bee
      await tester.pump();
      expect(find.text('1 of 1 Arabic words matched'), findsOneWidget);
      expect(find.byKey(const ValueKey('match_added')), findsNothing, reason: 'always a reason now');
      await tester.tap(find.byKey(const ValueKey('match_grammar')));
      await tester.pump();
      await tester.tap(find.byKey(const ValueKey('match_en_1'))); // 1
      await tester.pump();
      await tester.tap(find.byKey(const ValueKey('match_save')));
      await tester.pumpAndSettle();
      final e = (await store.waiting()).single;
      expect((e.baseText, e.text, e.onlyMatches), ('bee 1:1', '<w n="1">bee</w> <grammar>1</grammar>:1', true));
      expect(find.text('bee 1:1'), findsOneWidget, reason: 'the reader sees no tags');
      expect(find.text('Edited'), findsNothing, reason: 'matching changes no word');
      expect(Edits.current.state(tr, 'en.b', 1, 1).verified!.print, 'Print B');
      await tester.tap(find.byKey(const ValueKey('passage_menu_${tr}_en.b_1:1_')));
      await tester.pumpAndSettle();
      expect(find.text('Undo my word matching'), findsOneWidget);
      await tester.tap(find.text('Undo my word matching'));
      await tester.pumpAndSettle();
      expect(await store.waiting(), isEmpty);
    });

    testWidgets('a text the file cannot hold is refused with the reason', (tester) async {
      Edits.current = await Edits.open(db, store);
      settings.verseTranslations = ['en.b'];
      await pumpVerse(tester, 1, 1);
      await menu(tester, '${tr}_en.b_1:1_', 'Edit the text');
      await tester.enterText(find.byKey(const ValueKey('editor_piece_0')), 'bee\n\n\n1:1');
      await tester.tap(find.byKey(const ValueKey('editor_save')));
      await tester.pumpAndSettle();
      expect(find.text('Leave only one empty line between two paragraphs.'), findsOneWidget);
      expect(await store.waiting(), isEmpty);
    });

    testWidgets("an empty line starts a paragraph inside a verse, and keeps the matched words", (tester) async {
      Edits.current = await Edits.open(db, store);
      await db.update('quran_translation_text', {
        'text': '<w n="1">bee</w>\n<w n="2">1:1</w>',
      }, where: "edition_id = 'en.b' AND surah_no = 1 AND ayah_no = 1");
      settings.verseTranslations = ['en.b'];
      await pumpVerse(tester, 1, 1);
      await menu(tester, '${tr}_en.b_1:1_', 'Edit the text');
      expect(find.textContaining('an empty line starts a new paragraph'), findsOneWidget);
      await tester.enterText(find.byKey(const ValueKey('editor_piece_0')), 'bee\n\n1:1');
      await tester.tap(find.byKey(const ValueKey('editor_save')));
      await tester.pumpAndSettle();
      expect((await store.waiting()).single.text, '<w n="1">bee</w>\n\n<w n="2">1:1</w>');
      expect(find.text('bee\n\n1:1'), findsOneWidget);
    });

    testWidgets('leaving the editor keeps the typing as a draft, not shown and not sent', (tester) async {
      Edits.current = await Edits.open(db, store);
      settings.verseTranslations = ['en.b'];
      await pumpVerse(tester, 1, 1);
      await menu(tester, '${tr}_en.b_1:1_', 'Edit the text');
      await tester.enterText(find.byKey(const ValueKey('editor_piece_0')), 'bee half');
      await tester.pageBack();
      await tester.pumpAndSettle();
      expect(find.text('bee 1:1'), findsOneWidget);
      expect(await store.waiting(), isEmpty);
      await menu(tester, '${tr}_en.b_1:1_', 'Edit the text');
      expect(find.text('Your unsaved typing from last time.'), findsOneWidget);
      expect(find.text('bee half'), findsOneWidget);
      await tester.tap(find.text('Start again'));
      await tester.pumpAndSettle();
      expect(find.text('bee 1:1'), findsWidgets);
      expect(await store.find(tr, 'en.b', '1:1'), isNull);
    });

    testWidgets('a note is edited in its own sheet, under the edition that owns it', (tester) async {
      Edits.current = await Edits.open(db, store);
      settings.verseTranslations = ['en.a2'];
      await pumpVerse(tester, 1, 2);
      await tester.tap(find.byKey(const ValueKey('note_en.a2_1:2_1')));
      await tester.pumpAndSettle();
      await menu(tester, '${noteKind}_en.a1_1:2_1', 'Edit the text');
      await tester.enterText(find.byKey(const ValueKey('editor_piece_0')), 'note of 1:2, corrected');
      await tester.tap(find.byKey(const ValueKey('editor_save')));
      await tester.pumpAndSettle();
      final e = (await store.waiting()).single;
      expect((e.kind, e.editionId, e.place, e.part, e.baseText), (noteKind, 'en.a1', '1:2', '1', 'note of 1:2'));
      expect(find.text('note of 1:2, corrected'), findsOneWidget);
    });

    testWidgets('a new note: its marker is typed and saved, opens an empty note, which is then written', (
      tester,
    ) async {
      Edits.current = await Edits.open(db, store);
      settings.verseTranslations = ['en.a1'];
      await pumpVerse(tester, 1, 2);
      await menu(tester, '${tr}_en.a1_1:2_', 'Edit the text');
      await tester.enterText(find.byKey(const ValueKey('editor_piece_0')), 'three\uFFFC four[^1-B]');
      await tester.tap(find.byKey(const ValueKey('editor_save')));
      await tester.pumpAndSettle();
      expect((await store.waiting()).single.text, endsWith(' four[^1-B]'));
      Future<void> openNote() async {
        await tester.tap(find.byKey(const ValueKey('note_en.a1_1:2_1-B')));
        await tester.pumpAndSettle();
      }

      await openNote();
      expect(find.text('Note 1-B  \u00B7  1:2'), findsOneWidget);
      expect(find.byKey(const ValueKey('note_empty')), findsOneWidget);
      const menuOfNote = '${noteKind}_en.a1_1:2_1-B';
      await menu(tester, menuOfNote, 'Edit the text');
      // Typing left unsaved is kept, and is still a note that had no text.
      await tester.enterText(find.byKey(const ValueKey('editor_piece_0')), 'half');
      await tester.pageBack();
      await tester.pumpAndSettle();
      expect(find.byKey(const ValueKey('note_empty')), findsOneWidget);
      await menu(tester, menuOfNote, 'Edit the text');
      await tester.enterText(find.byKey(const ValueKey('editor_piece_0')), 'A new note.\nIts second paragraph.');
      await tester.tap(find.byKey(const ValueKey('editor_save')));
      await tester.pumpAndSettle();
      final e = (await store.waiting()).last;
      expect((e.kind, e.editionId, e.place, e.part, e.baseText), (noteKind, 'en.a1', '1:2', '1-B', null));
      expect(find.byKey(const ValueKey('note_empty')), findsNothing);
      expect(find.text('Its second paragraph.'), findsOneWidget);
      // Opened again it is there; taken back, it is empty again.
      await tester.tapAt(const Offset(250, 20));
      await tester.pumpAndSettle();
      await openNote();
      expect(find.text('A new note.'), findsOneWidget);
      await menu(tester, menuOfNote, 'Undo my correction');
      expect(find.byKey(const ValueKey('note_empty')), findsOneWidget);
    });

    testWidgets('without an edits store a marker without a note says that it is missing', (tester) async {
      settings.verseTranslations = ['en.a1'];
      await pumpVerse(tester, 1, 1);
      await tester.tap(find.byKey(const ValueKey('note_en.a1_1:1_1-A')));
      await tester.pumpAndSettle();
      expect(find.textContaining('missing from the source'), findsOneWidget);
    });
  });
}
