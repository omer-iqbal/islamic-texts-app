/// What "Verified" covers (the user, 2026-12-25): a verse of a translation together with the notes its
/// markers open, all the translations on the Verse screen in one go, and a tafsir's passage.
library;

import 'dart:io';

import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:mushaf_study/src/content.dart';
import 'package:mushaf_study/src/edits/label.dart';
import 'package:mushaf_study/src/edits/overlay.dart';
import 'package:mushaf_study/src/edits/store.dart';
import 'package:mushaf_study/src/notes/verse_groups.dart';
import 'package:mushaf_study/src/settings.dart';
import 'package:mushaf_study/src/tafsir.dart';
import 'package:mushaf_study/src/verse.dart';
import 'package:mushaf_study/src/words/progress.dart';
import 'package:path/path.dart' as p;
import 'package:shared_preferences/shared_preferences.dart';
import 'package:sqflite_common_ffi/sqflite_ffi.dart';

import 'edits_screens_test.dart' show addVerification;
import 'mushaf_choice_test.dart' as base;
import 'notes_test.dart' as notes;
import 'tafsir_test.dart' show tafsirDb;

const tr = translationKind;

/// t02_tafsir_db.py's table of verified passages: (edition, place, print), by the tester.
Future<void> addTafsirVerification(Database db, List<(String, String, String)> rows) async {
  await db.execute(
    'CREATE TABLE IF NOT EXISTS tafsir_verification (edition_id TEXT, place TEXT, print TEXT, verifier TEXT, '
    'verified_at TEXT)',
  );
  for (final (e, place, print) in rows) {
    await db.insert('tafsir_verification', {
      'edition_id': e,
      'place': place,
      'print': print,
      'verifier': 'tester',
      'verified_at': '2026-12-01T09:30:00Z',
    });
  }
}

void main() {
  late Directory dir;
  late Database db, tafsir;
  late EditsStore store;
  late Settings settings;
  late Content content;

  // notes_test: en.a1 has notes 1 on 1:1, 1:2 and 2:1 (and a marker 1-A without a note), en.a2 uses
  // them (1:2 and, with a marker 9 that has none, 2:1), en.b has none.
  setUp(() async {
    SharedPreferences.setMockInitialValues({});
    settings = await Settings.load();
    dir = await Directory.systemTemp.createTemp('edits_verified_test');
    db = await notes.makeDb();
    tafsir = await tafsirDb();
    content = await Content.forTest(db, await SharedPreferences.getInstance(), base.surahs, tafsir: tafsir);
    store = await EditsStore.open(p.join(dir.path, 'edits.sqlite'), factory: databaseFactoryFfiNoIsolate);
    await store.setVerifier(const Verifier('tester', 'A Tester'));
  });
  tearDown(() async {
    Edits.current = Edits.none;
    await store.close();
    await db.close();
    await tafsir.close();
    await dir.delete(recursive: true);
  });

  VerifiedPassage verse(String edition, String place, String text) =>
      (kind: tr, editionId: edition, place: place, text: text, print: 'P');

  group('a verse and its notes', () {
    test('a verification carries the notes that the verse\'s markers open', () async {
      final e = await Edits.open(db, store);
      await e.verify([
        verse('en.a1', '1:1', 'one[^1] two.[^1-A]'),
        verse('en.a2', '1:2', 'due[^1]'),
        verse('en.b', '1:1', 'bee 1:1'),
      ]);
      expect((await store.find(tr, 'en.a1', '1:1'))!.notes, [
        (edition: 'en.a1', at: '1:1', note: '1', text: 'first *great* note\nits second paragraph'),
      ], reason: 'the marker without a note has nothing to verify');
      expect((await store.find(tr, 'en.a2', '1:2'))!.notes!.single.edition, 'en.a1');
      expect((await store.find(tr, 'en.b', '1:1'))!.notes, isEmpty);
      expect(e.state(tr, 'en.a1', 1, 1).verified!.waiting, isTrue);
    });

    test('a marker of a neighbouring ayah\'s note covers that note', () async {
      await db.insert('quran_translation_text', {'edition_id': 'en.a2', 'surah_no': 1, 'ayah_no': 3, 'text': 'x[^1]'});
      final e = await Edits.open(db, store);
      await e.verify([verse('en.a2', '1:3', 'x[^1]')]);
      expect((await store.find(tr, 'en.a2', '1:3'))!.notes!.single.at, '1:1', reason: 'the first of its surah');
      await e.save(noteKind, 'en.a1', 1, 1, part: '1', base: 'first *great* note\nits second paragraph', text: 'New.');
      expect(e.state(tr, 'en.a2', 1, 3).verified, isNull);
    });

    test('a corrected note ends the verse\'s waiting verification, in every translation with that note', () async {
      final e = await Edits.open(db, store);
      await e.verify([
        verse('en.a1', '1:2', 'three[^1]'),
        verse('en.a2', '1:2', 'due[^1]'),
        verse('en.a1', '1:1', 'one[^1] two.[^1-A]'),
      ]);
      await e.save(noteKind, 'en.a1', 1, 2, part: '1', base: 'note of 1:2', text: 'note of 1:2!');
      expect(
        [for (final x in await store.waiting()) (x.kind, x.editionId, x.place)],
        [(tr, 'en.a1', '1:1'), (noteKind, 'en.a1', '1:2')],
      );
      // Verified again, with the corrected note; taking the correction back ends that one too.
      await e.verify([verse('en.a2', '1:2', 'due[^1]')]);
      expect((await store.find(tr, 'en.a2', '1:2'))!.notes!.single.text, 'note of 1:2!');
      expect(e.state(tr, 'en.a2', 1, 2).verified, isNotNull);
      await e.undo(noteKind, 'en.a1', '1:2', '1');
      expect(e.state(tr, 'en.a2', 1, 2).verified, isNull);
    });

    test('a note written after the verse was verified ends its mark; verified again, it is covered', () async {
      // en.a1's 1:1 has a marker 1-A without a note; the app's own mark was made without it.
      await addVerification(db, [('en.a1', 1, 1, '', 'P')]);
      final e = Edits.current = await Edits.open(db, store);
      const text = 'one[^1] two.[^1-A]';
      expect(e.state(tr, 'en.a1', 1, 1).verified, isNotNull);
      await e.verify([verse('en.a1', '1:1', text)]);
      expect([for (final n in (await store.waiting()).single.notes!) n.note], ['1']);
      await e.save(noteKind, 'en.a1', 1, 1, part: '1-A', base: null, text: 'new');
      expect(e.state(tr, 'en.a1', 1, 1).verified, isNull);
      await e.verify([verse('en.a1', '1:1', text)]);
      final v = (await store.waiting()).firstWhere((x) => x.kind == tr);
      expect([for (final n in v.notes!) (n.at, n.note, n.text)].last, ('1:1', '1-A', 'new'));
      expect(e.state(tr, 'en.a1', 1, 1).verified, isNotNull);
      // The same number elsewhere in the surah opens the note that waits.
      expect((await e.openedNote(db, 'en.a2', 1, 2, '1-A'))!.ayah, 1);
      await e.undo(noteKind, 'en.a1', '1:1', '1-A');
      expect(e.waiting(tr, 'en.a1', 1, 1), isNull, reason: 'it covered the note that is gone');
    });

    test('a new note has arrived when the build has it', () async {
      final e = await Edits.open(db, store);
      await e.save(noteKind, 'en.a1', 1, 1, part: '1-A', base: null, text: 'new');
      expect((await Edits.open(db, store)).waitingEdits, hasLength(1));
      await db.insert('quran_commentary', {
        'edition_id': 'en.a1',
        'seq': 9,
        'first_word_id': 1,
        'last_word_id': 2,
        'note_no': '1-A',
        'text': 'new',
      });
      expect((await Edits.open(db, store)).waitingEdits, isEmpty);
    });

    test('a corrected note keeps the verse\'s own waiting correction, without its mark', () async {
      final e = await Edits.open(db, store);
      await e.save(tr, 'en.a1', 1, 2, base: 'three[^1]', text: 'three![^1]', verified: true, print: 'P');
      await e.save(noteKind, 'en.a1', 1, 2, part: '1', base: 'note of 1:2', text: 'note of 1:2!');
      final x = (await store.find(tr, 'en.a1', '1:2'))!;
      expect((x.text, x.verified, x.baseText), ('three![^1]', false, 'three[^1]'));
    });

    test('the app\'s own verification of a verse is not shown while a correction to its note waits', () async {
      await addVerification(db, [('en.a1', 1, 2, '', 'P'), ('en.a2', 1, 2, '', 'P'), ('en.a1', 2, 1, '', 'P')]);
      await store.save(noteKind, 'en.a1', '1:2', part: '1', base: 'note of 1:2', text: 'note of 1:2!');
      final e = await Edits.open(db, store);
      expect([e.state(tr, 'en.a1', 1, 2).verified, e.state(tr, 'en.a2', 1, 2).verified], [null, null]);
      expect(e.state(tr, 'en.a1', 2, 1).verified, isNotNull, reason: 'another verse\'s note 1');
      await e.undo(noteKind, 'en.a1', '1:2', '1');
      expect(e.state(tr, 'en.a1', 1, 2).verified!.print, 'P');
    });

    test('an edit begun before the note got the print\'s Roman numerals has arrived with them', () async {
      Future<bool> waits(String base, String text, String app) async {
        await store.save(noteKind, 'en.a1', '1:2', part: '1', base: base, text: text);
        await db.update('quran_commentary', {'text': app}, where: "text LIKE 'note of 1:2%'");
        final e = await Edits.open(db, store);
        final out = e.note('en.a1', 1, 2, '1', app) != app || (await store.waiting()).isNotEmpty;
        await store.db.delete('edit');
        return out;
      }

      const old = 'note of 1:2, cf. 42:15 and 4:1', now = 'note of 1:2, cf. xlii. 15 and 4:1';
      expect(await waits(old, '$old!', '$now!'), isFalse);
      expect(await waits(old, '$old!', now), isTrue, reason: 'the build has the numerals, not the edit');
      const five = 'note of 1:2, 5:82, 5:3-5', print = 'note of 1:2, [v. 85](quran:5:82), [v. 4-5](quran:5:3-5)';
      expect(await waits(five, '$five!', '$print!'), isFalse, reason: 'the print numbers the verse otherwise');
      expect(await waits(now, 'note of 1:2, cf. xlii. 15 and iv. 1', now), isTrue, reason: 'the reader\'s own numeral');
    });

    test('an edit begun before the verses got curly quote marks has arrived with them', () async {
      Future<bool> waits(String base, String text, String app) async {
        await store.save(translationKind, 'en.a1', '1:2', base: base, text: text);
        await db.update('quran_translation_text', {
          'text': app,
        }, where: "edition_id = 'en.a1' AND surah_no = 1 AND ayah_no = 2");
        await Edits.open(db, store);
        final out = (await store.waiting()).isNotEmpty;
        await store.db.delete('edit');
        return out;
      }

      const old = 'Say: "The King\'s"', now = 'Say: \u201CThe King\u2019s\u201D';
      expect(await waits(old, 'Then say: "The King\'s"', 'Then say: \u201CThe King\u2019s\u201D'), isFalse);
      expect(await waits(old, 'Then say: "The King\'s"', now), isTrue, reason: 'the build has the marks, not the edit');
      expect(await waits(now, old, now), isTrue, reason: 'the reader wants the straight marks');
    });

    test('a verification has arrived only when the build has the same notes', () async {
      final e = await Edits.open(db, store);
      await e.verify([verse('en.a1', '1:2', 'three[^1]'), verse('en.a1', '2:1', 'four[^1]')]);
      await addVerification(db, [('en.a1', 1, 2, '', 'P'), ('en.a1', 2, 1, '', 'P')]);
      await db.update('quran_commentary', {'text': 'another note'}, where: 'seq = 3');
      await Edits.open(db, store);
      expect([for (final x in await store.waiting()) x.place], ['2:1']);
    });
  });

  // The databases are read for real (sqflite_ffi): let them answer, then draw.
  Future<void> settle(WidgetTester tester) async {
    for (var i = 0; i < 3; i++) {
      await tester.runAsync(() => Future<void>.delayed(const Duration(milliseconds: 40)));
      await tester.pumpAndSettle();
    }
  }

  Future<void> openEdits(WidgetTester tester, [Future<void> Function()? also]) async {
    await tester.runAsync(() async {
      Edits.current = await Edits.open(db, store);
      await also?.call();
    });
  }

  Future<List<TextEdit>> waiting(WidgetTester tester) async => (await tester.runAsync(store.waiting))!;

  Future<void> pump(WidgetTester tester, Widget home) async {
    tester.view.physicalSize = const Size(500, 1800);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.reset);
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
    await settle(tester);
  }

  Future<void> openMenu(WidgetTester tester, String key) async {
    await tester.tap(find.byKey(ValueKey('passage_menu_$key')));
    await settle(tester);
  }

  Future<void> answerPrint(WidgetTester tester, String print, {required String of}) async {
    expect(tester.widget<Text>(find.byKey(const ValueKey('print_of'))).data, of);
    await tester.enterText(find.byKey(const ValueKey('print_field')), print);
    await tester.tap(find.text('OK'));
    await settle(tester);
  }

  testWidgets('the menu says the notes are covered; the note\'s sheet shows its verse\'s mark', (tester) async {
    await openEdits(tester, () => store.setPrint('en.a2', 'P'));
    settings.verseTranslations = ['en.a2'];
    await pump(tester, VerseScreen(content: content, surah: 1, ayah: 2));
    await openMenu(tester, '${tr}_en.a2_1:2_');
    expect(find.text('Verified, all translations here'), findsNothing, reason: 'only one is shown');
    await tester.tap(find.text('Verified with its notes'));
    await settle(tester);
    expect(find.text('Verified with its notes by A Tester against P'), findsOneWidget);
    await tester.tap(find.byKey(const ValueKey('note_en.a2_1:2_1')));
    await settle(tester);
    final sheet = find.byKey(const ValueKey('note_sheet'));
    expect(find.descendant(of: sheet, matching: find.text('Verified')), findsOneWidget);
    // The note has no mark of its own to give: its menu and its editor only correct it.
    await openMenu(tester, '${noteKind}_en.a1_1:2_1');
    expect(find.textContaining('Verified against'), findsNothing);
    expect(find.text('Not verified'), findsNothing);
    await tester.tap(find.text('Edit the text'));
    await settle(tester);
    expect(find.byKey(const ValueKey('editor_save_verified')), findsNothing);
    expect(find.byKey(const ValueKey('editor_print')), findsNothing);
    await tester.enterText(find.byKey(const ValueKey('editor_piece_0')), 'note of 1:2, corrected');
    await tester.tap(find.byKey(const ValueKey('editor_save')));
    await settle(tester);
    expect(find.text('Verified'), findsNothing, reason: 'the verse was verified with another note');
    expect(find.descendant(of: sheet, matching: find.text('Edited')), findsOneWidget);
  });

  testWidgets('a tap on the three dots themselves, or beside them at the page\'s edge, opens the menu', (tester) async {
    await openEdits(tester);
    settings.verseTranslations = ['en.b'];
    await pump(tester, VerseScreen(content: content, surah: 1, ayah: 1));
    final dots = tester.getCenter(find.byIcon(Icons.more_vert));
    final edge = tester.getTopRight(find.byKey(const ValueKey('vt_en.b'))).dx;
    expect(dots.dx, closeTo(edge, 1), reason: 'the dots stand at the right edge of the text');
    for (final d in const [Offset.zero, Offset(-20, 0), Offset(12, 0), Offset(4, 12)]) {
      await tester.tapAt(dots + d);
      await settle(tester);
      expect(find.text('Edit the text'), findsOneWidget, reason: 'a tap $d from the dots');
      await tester.tapAt(const Offset(20, 1700)); // closes the menu
      await settle(tester);
    }
    await tester.tapAt(dots + const Offset(-60, 0));
    await settle(tester);
    expect(find.text('Edit the text'), findsNothing, reason: 'the name beside them is not a button');
  });

  testWidgets('one menu item verifies every translation on the screen, asking each printed copy once', (tester) async {
    await openEdits(tester);
    settings.verseTranslations = ['en.a1', 'en.a2', 'en.b'];
    await pump(tester, VerseScreen(content: content, surah: 1, ayah: 1));
    // A question left unanswered: nothing is recorded.
    await openMenu(tester, '${tr}_en.b_1:1_');
    await tester.tap(find.text('Verified, all translations here'));
    await settle(tester);
    await answerPrint(tester, 'Bee 1999', of: '1:1 · Author B');
    await tester.tap(find.text('Cancel'));
    await settle(tester);
    expect(await waiting(tester), isEmpty);

    await openMenu(tester, '${tr}_en.b_1:1_');
    await tester.tap(find.text('Verified, all translations here'));
    await settle(tester);
    await answerPrint(tester, 'Bee 1999', of: '1:1 · Author B');
    await answerPrint(tester, 'Noted 1990', of: '1:1 · Author A · Noted');
    await answerPrint(tester, 'Plain 1991', of: '1:1 · Author A · Plain');
    expect(find.text('3 translations verified by A Tester'), findsOneWidget);
    expect(
      {for (final x in await waiting(tester)) x.editionId: x.print},
      {'en.b': 'Bee 1999', 'en.a1': 'Noted 1990', 'en.a2': 'Plain 1991'},
    );
    expect((await waiting(tester)).firstWhere((x) => x.editionId == 'en.a1').notes, hasLength(1));
    expect(find.text('Verified'), findsNWidgets(3));
    await openMenu(tester, '${tr}_en.b_1:1_');
    expect(find.text('Verified, all translations here'), findsNothing, reason: 'they all are');
  });

  group('the verses set together in the print', () {
    // Surah 1 has 7 ayahs: 1, 2-5 and 6-7 are the groups.
    Future<void> addGroups([List<(int, int)> groups = const [(1, 1), (2, 5), (6, 7)]]) async {
      await db.execute('DROP TABLE IF EXISTS quran_translation_group');
      await db.execute(
        'CREATE TABLE quran_translation_group (edition_id TEXT, surah_no INTEGER, first_ayah INTEGER, last_ayah INTEGER)',
      );
      for (final (a, b) in groups) {
        await db.insert('quran_translation_group', {
          'edition_id': 'en.a1',
          'surah_no': 1,
          'first_ayah': a,
          'last_ayah': b,
        });
      }
    }

    test('a surah\'s groups, and one changed', () async {
      await addGroups();
      final g = (await verseGroups(db, 1))['en.a1']!;
      List<(int, int)> all(SurahGroups g) => {for (var a = 1; a <= 7; a++) g.of(a)}.toList();
      expect(all(g), [(1, 1), (2, 5), (6, 7)]);
      expect(all(g.withGroup(2, 3)), [(1, 1), (2, 3), (4, 5), (6, 7)], reason: 'the rest stays together');
      expect(all(g.withGroup(4, 6)), [(1, 1), (2, 3), (4, 6), (7, 7)]);
      expect(all(g.withGroup(1, 7)), [(1, 7)]);
      expect(await verseGroups(db, 2), isEmpty);
    });

    testWidgets('are shown with the verse and corrected from its menu', (tester) async {
      await tester.runAsync(addGroups);
      await openEdits(tester, () => Edits.current.verify([verse('en.a1', '1:2', 'three[^1]')]));
      settings.verseTranslations = ['en.a1', 'en.a2'];
      await pump(tester, VerseScreen(content: content, surah: 1, ayah: 2));
      expect(find.text('verses 2\u20135'), findsOneWidget, reason: 'en.a2 has no groups');

      Future<void> correct(String first, String last) async {
        await openMenu(tester, '${tr}_en.a1_1:2_');
        await tester.tap(find.text('Correct the group of verses'));
        await settle(tester);
        await tester.enterText(find.byKey(const ValueKey('group_first')), first);
        await tester.enterText(find.byKey(const ValueKey('group_last')), last);
        await settle(tester);
      }

      bool canSave() => tester.widget<FilledButton>(find.byKey(const ValueKey('group_save'))).onPressed != null;
      Future<void> save() async {
        await tester.tap(find.byKey(const ValueKey('group_save')));
        await settle(tester);
      }

      await correct('3', '5');
      expect(canSave(), isFalse, reason: 'the verse itself is not in it');
      await tester.enterText(find.byKey(const ValueKey('group_first')), '1');
      await tester.enterText(find.byKey(const ValueKey('group_last')), '8');
      await settle(tester);
      expect(canSave(), isFalse, reason: 'the surah has 7 verses');
      await tester.enterText(find.byKey(const ValueKey('group_last')), '3');
      await settle(tester);
      await save();
      expect(find.text('verses 1\u20133'), findsOneWidget);
      expect((find.text('Verified').evaluate().length, find.text('Edited').evaluate().length), (1, 0));
      expect(
        [
          for (final x in await waiting(tester))
            if (x.kind == groupKind) (x.place, x.baseText, x.text),
        ],
        [('1:2', 'first', 'joined'), ('1:4', 'joined', 'first')],
      );
      await correct('2', '2');
      await save();
      expect(find.text('verse 2'), findsOneWidget);
      await correct('2', '5');
      await save();
      expect(find.text('verses 2\u20135'), findsOneWidget);
      expect([for (final x in await waiting(tester)) x.kind], [tr], reason: 'the app\'s own groups again');
    });

    test('are cleared when the build has them', () async {
      await addGroups();
      final e = await Edits.open(db, store);
      await e.saveGroup('en.a1', (await verseGroups(db, 1))['en.a1']!, 2, 3);
      await store.save(groupKind, 'en.b', '1:2', base: groupFirst, text: groupJoined);
      expect(await store.waiting(), hasLength(2));
      await addGroups([(1, 1), (2, 3), (4, 5), (6, 7)]);
      await Edits.open(db, store);
      expect([for (final x in await store.waiting()) x.editionId], ['en.b'], reason: 'it has no groups here');
    });
  });

  group('the page in the print', () {
    Future<void> addPages(int page, [int? last]) async {
      await db.execute('DROP TABLE IF EXISTS quran_translation_page');
      await db.execute(
        'CREATE TABLE quran_translation_page (edition_id TEXT, surah_no INTEGER, ayah_no INTEGER, page INTEGER, '
        'last_page INTEGER)',
      );
      await db.insert('quran_translation_page', {
        'edition_id': 'en.b',
        'surah_no': 1,
        'ayah_no': 1,
        'page': page,
        'last_page': last ?? page,
      });
    }

    testWidgets('is corrected from the menu, shown at once, and leaves the verification alone', (tester) async {
      await tester.runAsync(() => addPages(306));
      await openEdits(tester, () => Edits.current.verify([verse('en.b', '1:1', 'bee 1:1')]));
      settings.verseTranslations = ['en.a1', 'en.b'];
      await pump(tester, VerseScreen(content: content, surah: 1, ayah: 1));
      await openMenu(tester, '${tr}_en.a1_1:1_');
      expect(find.text('Correct the page number'), findsNothing, reason: 'no page is known for it');
      await tester.tapAt(const Offset(20, 1700));
      await settle(tester);

      Future<void> correct(String to) async {
        await openMenu(tester, '${tr}_en.b_1:1_');
        await tester.tap(find.text('Correct the page number'));
        await settle(tester);
        await tester.enterText(find.byKey(const ValueKey('page_field')), to);
        await settle(tester);
      }

      await correct('');
      expect(tester.widget<FilledButton>(find.byKey(const ValueKey('page_save'))).onPressed, isNull);
      await tester.enterText(find.byKey(const ValueKey('page_field')), '305');
      await settle(tester);
      await tester.tap(find.byKey(const ValueKey('page_save')));
      await settle(tester);
      expect(find.text('p. 305'), findsOneWidget);
      expect(find.text('Verified'), findsOneWidget);
      expect(find.text('Edited'), findsNothing, reason: 'the text is not corrected');
      final e = (await waiting(tester)).firstWhere((x) => x.kind == pageKind);
      expect((e.editionId, e.place, e.baseText, e.text, e.verified), ('en.b', '1:1', '306', '305', false));
      await correct('306');
      await tester.tap(find.byKey(const ValueKey('page_save')));
      await settle(tester);
      expect(find.text('p. 306'), findsOneWidget);
      expect([for (final x in await waiting(tester)) x.kind], [tr], reason: 'the app\'s own page again: taken back');
    });

    testWidgets('goes on to a later page', (tester) async {
      await tester.runAsync(() => addPages(890));
      await openEdits(tester);
      settings.verseTranslations = ['en.b'];
      await pump(tester, VerseScreen(content: content, surah: 1, ayah: 1));
      await openMenu(tester, '${tr}_en.b_1:1_');
      await tester.tap(find.text('Correct the page number'));
      await settle(tester);
      await tester.enterText(find.byKey(const ValueKey('page_last_field')), '891');
      await settle(tester);
      await tester.tap(find.byKey(const ValueKey('page_save')));
      await settle(tester);
      expect(find.text('pp. 890\u2013891'), findsOneWidget);
      final e = (await waiting(tester)).single;
      expect((e.baseText, e.text), ('890', '890-891'));
      await tester.runAsync(() async {
        await Edits.open(db, store);
        expect(await store.waiting(), hasLength(1));
        await addPages(890, 891);
        await Edits.open(db, store);
        expect(await store.waiting(), isEmpty);
      });
    });

    test('of a correction made before the app knew the last page: that one stays', () async {
      await addPages(890, 891);
      final e = await Edits.open(db, store);
      await e.savePage('en.b', '1:1', base: '890', page: '889');
      expect(e.pageAt('en.b', '1:1', '890-891'), '889-891');
      await Edits.open(db, store);
      expect(await store.waiting(), hasLength(1));
      await addPages(889, 891);
      await Edits.open(db, store);
      expect(await store.waiting(), isEmpty);
    });

    test('is cleared when the build has it', () async {
      await addPages(306);
      final e = await Edits.open(db, store);
      await e.savePage('en.b', '1:1', base: '306', page: '305');
      await e.savePage('a', '1:1-2', base: '1:2', page: '1:1');
      await e.savePage('b', '1:1', base: '7:1', page: '7:2');
      await (await Edits.open(db, store)).openTafsir(tafsir);
      expect(await store.waiting(), hasLength(3));
      await addPages(305);
      await tafsir.update('tafsir_passage', {'first_page': '1:1'}, where: "edition_id = 'a' AND place = '1:1-2'");
      await addTafsirVerification(tafsir, []);
      final next = await Edits.open(db, store);
      expect(await store.waiting(), hasLength(2));
      await next.openTafsir(tafsir);
      expect([for (final x in await store.waiting()) x.editionId], ['b']);
    });

    testWidgets('of a note is corrected in its window, and set for a note that has none', (tester) async {
      Future<void> notePages(List<(String, int)> pages) async {
        await db.execute('DROP TABLE IF EXISTS quran_note_page');
        await db.execute(
          'CREATE TABLE quran_note_page (edition_id TEXT, surah_no INTEGER, ayah_no INTEGER, note_no TEXT, page INTEGER, '
          'last_page INTEGER)',
        );
        for (final (no, page) in pages) {
          await db.insert('quran_note_page', {
            'edition_id': 'en.a1',
            'surah_no': 1,
            'ayah_no': 1,
            'note_no': no,
            'page': page,
            'last_page': page,
          });
        }
      }

      await tester.runAsync(() => notePages([('1', 15)]));
      await openEdits(tester);
      settings.verseTranslations = ['en.a1'];
      for (final (no, choice, to) in [('1', 'Correct the page number', '16'), ('1-A', 'Set the page number', '17')]) {
        await pump(tester, VerseScreen(content: content, surah: 1, ayah: 1));
        await tester.tap(find.byKey(ValueKey('note_en.a1_1:1_$no')));
        await settle(tester);
        await openMenu(tester, '${noteKind}_en.a1_1:1_$no');
        await tester.tap(find.text(choice));
        await settle(tester);
        await tester.enterText(find.byKey(const ValueKey('page_field')), to);
        await settle(tester);
        await tester.tap(find.byKey(const ValueKey('page_save')));
        await settle(tester);
        expect(find.text('p. $to'), findsOneWidget);
        Navigator.of(tester.element(find.byKey(const ValueKey('note_sheet')))).pop();
        await settle(tester);
      }
      expect(
        [for (final e in await waiting(tester)) (e.kind, e.place, e.part, e.baseText, e.text)],
        [(pageKind, '1:1', '1', '15', '16'), (pageKind, '1:1', '1-A', '', '17')],
      );
      expect(Edits.current.pageAt('en.a1', '1:1', '14'), '14', reason: "the verse's own page is another");
      // They wait until the build has them.
      await tester.runAsync(() async {
        await notePages([('1', 16)]);
        await Edits.open(db, store);
        expect([for (final e in await store.waiting()) e.part], ['1-A']);
        await notePages([('1', 16), ('1-A', 17)]);
        await Edits.open(db, store);
        expect(await store.waiting(), isEmpty);
      });
    });

    testWidgets('stands in one line with the badge', (tester) async {
      await tester.runAsync(() => addPages(306));
      await openEdits(tester, () => Edits.current.verify([verse('en.b', '1:1', 'bee 1:1')]));
      settings.verseTranslations = ['en.b'];
      await pump(tester, VerseScreen(content: content, surah: 1, ayah: 1));
      final page = tester.getCenter(find.text('p. 306')).dy;
      expect(tester.getCenter(find.text('Verified')).dy, closeTo(page, 0.6));
      expect(tester.getCenter(find.text('Author B')).dy, closeTo(page, 0.6));
    });

    testWidgets('of a commentary has its volume too, and moves its pages', (tester) async {
      await openEdits(tester);
      settings.verseTranslations = ['en.b'];
      await pump(tester, VerseScreen(content: content, surah: 1, ayah: 1));
      await tester.tap(find.byKey(const ValueKey('tafsir_a_1:1-2')));
      await settle(tester);
      expect(find.text('Surah 1, ayahs 1\u20132 \u00B7 vol. 1, pp. 2\u20134'), findsOneWidget);
      Future<void> correct(String first, String last) async {
        await openMenu(tester, '${tafsirKind}_a_1:1-2_');
        await tester.tap(find.text('Correct the page number'));
        await settle(tester);
        await tester.enterText(find.byKey(const ValueKey('page_field')), first);
        await tester.enterText(find.byKey(const ValueKey('page_last_field')), last);
        await settle(tester);
        await tester.tap(find.byKey(const ValueKey('page_save')));
        await settle(tester);
      }

      await correct('1', '4');
      expect(find.text('Surah 1, ayahs 1\u20132 \u00B7 vol. 1, pp. 1\u20134'), findsOneWidget);
      expect(((await waiting(tester)).single.baseText, (await waiting(tester)).single.text), ('1:2-4', '1:1-4'));
      await correct('1', '3');
      expect(find.text('Surah 1, ayahs 1\u20132 \u00B7 vol. 1, pp. 1\u20133'), findsOneWidget);
      await correct('6', '');
      expect(find.text('Surah 1, ayahs 1\u20132 \u00B7 vol. 1, p. 6'), findsOneWidget);
    });
  });

  group('a commentary', () {
    const text = 'A FIRST\n\n<page n="1:3"/>A SECOND (\u00AC1)\n<page n="1:4"/>A THIRD';
    VerifiedPassage comment(String edition, String place, String text) =>
        (kind: tafsirKind, editionId: edition, place: place, text: text, print: 'P');

    test('a mark is cleared when the build has it, and dropped when the passage\'s text is another', () async {
      final e = await Edits.open(db, store);
      await e.verify([comment('a', '1:1-2', text), comment('b', '1:1', 'B ONE'), comment('b', '1:2', 'B two, before')]);
      expect(e.stateAt(tafsirKind, 'a', '1:1-2').verified!.waiting, isTrue);
      await addVerification(db, []); // the table of people
      await addTafsirVerification(tafsir, [('a', '1:1-2', 'P'), ('a', '2:1', 'Another print')]);
      final next = await Edits.open(db, store);
      expect((await store.waiting()).length, 3, reason: 'the commentaries are not open yet');
      await next.openTafsir(tafsir);
      expect([for (final x in await store.waiting()) (x.editionId, x.place)], [('b', '1:1')]);
      final v = next.stateAt(tafsirKind, 'a', '1:1-2').verified!;
      expect((v.waiting, v.by, v.date), (false, 'A Tester', '2026-12-01'));
      expect(next.stateAt(tafsirKind, 'a', '2:1').verified!.print, 'Another print');
      expect(next.stateAt(tafsirKind, 'b', '1:2').verified, isNull, reason: 'that text is not in this build');
    });

    test('a work whose every passage is verified says so in its name', () async {
      await addTafsirVerification(tafsir, [('b', '1:1', 'P'), ('b', '1:2', 'P'), ('b', '1:2', 'Q'), ('a', '2:1', 'P')]);
      expect([for (final e in await tafsirEditions(tafsir)) e.title], ['Work B (verified)', 'Work A']);
    });

    testWidgets('it is verified at its end or from its menu; the work\'s own print is suggested', (tester) async {
      await openEdits(tester);
      settings.verseTranslations = ['en.b'];
      await pump(tester, VerseScreen(content: content, surah: 1, ayah: 1));
      final row = find.byKey(const ValueKey('tafsir_a_1:1-2'));
      expect(find.descendant(of: row, matching: find.textContaining('verified')), findsNothing);
      await tester.tap(row);
      await settle(tester);
      await tester.tap(find.byKey(const ValueKey('verify_at_end')));
      await settle(tester);
      expect(tester.widget<TextField>(find.byKey(const ValueKey('print_field'))).controller!.text, 'Print of Work A');
      await tester.tap(find.text('OK'));
      await settle(tester);
      final e = (await waiting(tester)).single;
      expect((e.kind, e.editionId, e.place, e.part), (tafsirKind, 'a', '1:1-2', ''));
      expect((e.baseText, e.text, e.print, e.verifier), (text, null, 'Print of Work A', 'tester'));
      expect(e.notes, isEmpty);
      expect(find.byKey(const ValueKey('verify_at_end')), findsNothing);
      expect(find.byKey(const ValueKey('verified_badge')), findsNWidgets(2), reason: 'under the title and at the end');
      // Its menu verifies and names the printed copy; a commentary is not corrected here.
      await openMenu(tester, '${tafsirKind}_a_1:1-2_');
      expect(find.text('Edit the text'), findsNothing);
      await tester.tap(find.text('Name the printed copy'));
      await settle(tester);
      await answerPrint(tester, 'Another printing', of: 'Work A · Surah 1, ayahs 1–2');
      expect(await tester.runAsync(() => store.printFor('a')), 'Another printing');
      await openMenu(tester, '${tafsirKind}_a_1:1-2_');
      await tester.tap(find.text('Not verified'));
      await settle(tester);
      expect(await waiting(tester), isEmpty);
      expect(find.byKey(const ValueKey('verify_at_end')), findsOneWidget);
      await tester.tap(find.byKey(const ValueKey('verify_at_end')));
      await settle(tester);
      await tester.pageBack();
      await settle(tester);
      expect(find.descendant(of: row, matching: find.textContaining('verified')), findsOneWidget);
    });

    testWidgets('without an edits store there is no menu and no button', (tester) async {
      final e = (await tester.runAsync(() => tafsirEditions(tafsir)))!.firstWhere((e) => e.id == 'a');
      final p = (await tester.runAsync(() => tafsirPassage(tafsir, 'a', '2:1')))!;
      await pump(tester, TafsirScreen(db: tafsir, edition: e, passage: p));
      expect(find.byType(PassageMenu), findsNothing);
      expect(find.byKey(const ValueKey('verify_at_end')), findsNothing);
    });

    testWidgets('Progress counts each work\'s verified passages and opens one', (tester) async {
      await tester.runAsync(() => addTafsirVerification(tafsir, [('a', '2:1', 'P')]));
      await openEdits(tester, () async {
        await Edits.current.openTafsir(tafsir);
        await Edits.current.verify([comment('a', '1:intro', 'A INTRO')]);
      });
      final list = (await tester.runAsync(() => loadTafsirProgress(tafsir, Edits.current)))!;
      expect(
        [for (final x in list) (x.edition.id, x.verified, x.passages, x.waiting)].toString(),
        '[(a, [1:intro, 2:1], 3, 1), (b, [], 2, 0)]',
      );
      expect(
        tafsirProgressSummary(list.first),
        'Verified 2 of 3 passages\n1 on this phone, not yet in the app\'s text',
      );
      await pump(tester, ProgressScreen(content: content));
      expect(find.text('Commentaries'), findsOneWidget);
      await tester.tap(find.byKey(const ValueKey('progress_tafsir_a')));
      await settle(tester);
      await tester.tap(find.byKey(const ValueKey('progress_tafsir_a_2:1')));
      await settle(tester);
      expect(find.byType(TafsirScreen), findsOneWidget);
      expect(find.byKey(const ValueKey('verified_badge')), findsNWidgets(2));
    });
  });
}
