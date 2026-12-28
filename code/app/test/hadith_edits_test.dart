/// Correcting a hadith's Arabic and verifying it against the print (the user, 2026-12-28): the menu at the Arabic, the
/// waiting correction over the stored words, its page, and the marks that go once a build has them.
library;

import 'dart:io';

import 'package:flutter/rendering.dart' show RenderParagraph;
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:mushaf_study/src/content.dart';
import 'package:mushaf_study/src/edits/editor.dart';
import 'package:mushaf_study/src/edits/hadith_text.dart';
import 'package:mushaf_study/src/edits/overlay.dart';
import 'package:mushaf_study/src/edits/store.dart';
import 'package:mushaf_study/src/hadith.dart';
import 'package:mushaf_study/src/settings.dart';
import 'package:mushaf_study/src/words/progress.dart';
import 'package:path/path.dart' as p;
import 'package:shared_preferences/shared_preferences.dart';
import 'package:sqflite_common_ffi/sqflite_ffi.dart';

import 'edits_screens_test.dart' show addVerification;
import 'hadith_screen_test.dart' show makeHadithDb, naam, qal, qalV;
import 'mushaf_choice_test.dart' as base;
import 'notes_test.dart' as notes;

const edition = 'print-one';
const collection = HadithCollection('muslim', '', 'Sahih Muslim');

/// The app's Muslim 1: three words of the chain, a new line, one word of the text.
const stored = '$qalV: $naam $qalV\n$naam.';

void main() {
  late Directory dir;
  late Database db, hadith;
  late EditsStore store;
  late Settings settings;
  late Content content;

  setUp(() async {
    SharedPreferences.setMockInitialValues({});
    settings = await Settings.load();
    dir = await Directory.systemTemp.createTemp('hadith_edits_test');
    db = await notes.makeDb();
    await addVerification(db, []);
    hadith = await makeHadithDb(p.join(dir.path, 'hadith.sqlite'));
    await hadith.execute('CREATE TABLE hadith_collection (id TEXT, edition TEXT, print_source TEXT)');
    await hadith.insert('hadith_collection', {
      'id': 'muslim',
      'edition': 'Print One, 1999',
      'print_source': 'data/text/hadith/muslim/$edition/shamela4',
    });
    await hadith.update('hadith', {'vol': '1', 'page': '12'});
    await hadith.insert('hadith_ref', {'hadith_key': 'muslim:1', 'scheme': 'print_vol_page', 'value': '1:12'});
    await hadith.update('hadith_text', {
      'words': '$qalV\t\t:\ti\t7\t\n$naam\t\t\ti\t\t\n$qalV\t\t\ti\t\t\n$naam\t\t.\tm\t\t',
    });
    await hadith.execute('CREATE TABLE hadith_paragraph (hadith_key TEXT, position INT, why TEXT)');
    await hadith.insert('hadith_paragraph', {'hadith_key': 'muslim:1', 'position': 4, 'why': 'x'});
    content = await Content.forTest(
      db,
      await SharedPreferences.getInstance(),
      base.surahs,
      hadith: hadith,
      collections: const [collection],
    );
    store = await EditsStore.open(p.join(dir.path, 'edits.sqlite'), factory: databaseFactoryFfiNoIsolate);
    await store.setVerifier(const Verifier('tester', 'A Tester'));
  });
  tearDown(() async {
    Edits.current = Edits.none;
    await store.close();
    await hadith.close();
    await db.close();
    await dir.delete(recursive: true);
  });

  /// hadith_db.py's tables of what the user reviewed.
  Future<void> build(String text, {bool verified = true}) async {
    await hadith.execute('CREATE TABLE hadith_reviewed (hadith_key TEXT, text TEXT)');
    await hadith.insert('hadith_reviewed', {'hadith_key': 'muslim:1', 'text': text});
    await hadith.execute(
      'CREATE TABLE hadith_text_verification (edition_id TEXT, hadith_key TEXT, print TEXT, verifier TEXT, '
      'verified_at TEXT)',
    );
    if (!verified) return;
    await hadith.insert('hadith_text_verification', {
      'edition_id': edition,
      'hadith_key': 'muslim:1',
      'print': 'P',
      'verifier': 'tester',
      'verified_at': '2026-12-28T10:00:00Z',
    });
  }

  group('the corrected words', () {
    HadithWord w(int n, String text, String part) => HadithWord(n, text, '', '', part, n);
    final words = [w(1, '\u0628', 'isnad'), w(2, '\u062A', 'isnad'), w(3, '\u062C', 'isnad'), w(4, '\u062F', 'matn')];

    test('keep the isnad mark and the analysis of the words they stand for', () {
      final c = correctedHadith('(\u0628\u064E \u062A \u0631 \u062C:\n\u062F', words);
      expect(
        [for (final x in c.words) (x.position, x.pre, x.text, x.post, x.part, x.analysis)],
        [
          (1, '(', '\u0628\u064E', '', 'isnad', 1),
          (2, '', '\u062A', '', 'isnad', 2),
          (3, '', '\u0631', '', 'isnad', null),
          (4, '', '\u062C', ':', 'isnad', 3),
          (5, '', '\u062F', '', 'matn', 4),
        ],
      );
      expect(c.starts, {5});
      expect(c.stored, [0, 1, null, 2, 3]);
    });

    test('a word written anew keeps the mark, not the analysis; a word left out moves nothing', () {
      final anew = correctedHadith('\u0628 \u0631 \u062C \u062F', words);
      expect(anew.stored, [0, null, 2, 3]);
      expect(anew.words[1].part, 'isnad');
      expect(correctedHadith('\u0628 \u062C \u062F', words).stored, [0, 2, 3]);
      expect(correctedHadith('\u0628 \u062A - \u062C \u062F', words).words[1].post, ' -');
    });
  });

  test('the text to correct is the shown words, a line for each of the print\'s', () async {
    final a = (await loadHadithArabic(hadith, 'muslim:1'))!;
    expect((a.editionId, a.print, a.page, a.text), (edition, 'Print One, 1999', '1:12', stored));
    await build('$stored $qal');
    expect((await loadHadithArabic(hadith, 'muslim:1'))!.text, '$stored $qal');
  });

  test('the reader\'s marks go when the build has them', () async {
    var e = await Edits.open(db, store);
    const corrected = '$stored $qal';
    await e.saveAt(hadithTextKind, edition, 'muslim:1', base: stored, text: corrected, verified: true, print: 'P');
    await e.savePage(edition, 'muslim:1', base: '1:12', page: '1:11');
    await build(stored);
    e = await Edits.open(db, store);
    await e.openHadith(hadith);
    expect(await store.waiting(), hasLength(2), reason: 'the build has another text and page');
    await hadith.update('hadith_reviewed', {'text': corrected});
    await hadith.update('hadith', {'page': '11'});
    e = await Edits.open(db, store);
    await e.openHadith(hadith);
    expect(await store.waiting(), isEmpty);
    expect(e.stateAt(hadithTextKind, edition, 'muslim:1').verified!.by, 'A Tester');
  });

  group('on the screen', () {
    Future<void> settle(WidgetTester tester) async {
      for (var i = 0; i < 6; i++) {
        await tester.runAsync(() => Future<void>.delayed(const Duration(milliseconds: 20)));
        await tester.pumpAndSettle();
      }
    }

    Future<void> pump(WidgetTester tester, Widget home) async {
      tester.view.physicalSize = const Size(500, 1400);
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

    Widget screen() => HadithScreen(
      content: content,
      collection: collection,
      book: const HadithBook(1, '1', '', 'Faith', 1, null, null),
      keys: const ['muslim:1'],
      index: 0,
    );

    Future<void> menu(WidgetTester tester, String item) async {
      await tester.tap(find.byKey(const ValueKey('passage_menu_hadith_text_print-one_muslim:1_')));
      await settle(tester);
      await tester.tap(find.text(item));
      await settle(tester);
    }

    testWidgets('a correction shows at once, with its own lines; it is verified, and undone', (tester) async {
      await tester.runAsync(() async => Edits.current = await Edits.open(db, store));
      await pump(tester, screen());
      expect(find.text('vol. 1, p. 12'), findsOneWidget);
      expect(find.byKey(const ValueKey('hadith_paragraph_1')), findsOneWidget);
      await menu(tester, 'Edit the text');
      expect(find.byType(EditorScreen), findsOneWidget);
      final field = tester.widget<TextField>(find.byKey(const ValueKey('editor_piece_0')));
      expect((field.controller!.text, field.textDirection), (stored, TextDirection.rtl));
      expect(
        tester.widget<TextField>(find.byKey(const ValueKey('editor_print'))).controller!.text,
        'Print One, 1999',
        reason: 'the print it is a copy of is suggested',
      );
      await tester.enterText(find.byKey(const ValueKey('editor_piece_0')), '$qalV: $naam $qal $qalV $naam.');
      await tester.tap(find.byKey(const ValueKey('editor_save_verified')));
      await settle(tester);
      expect(find.byType(EditorScreen), findsNothing);
      expect(find.text('Verified'), findsOneWidget);
      expect(find.byKey(const ValueKey('hadith_paragraph_1')), findsNothing, reason: 'the line break is gone');
      expect(find.byKey(const ValueKey('hw_muslim:1#5')), findsOneWidget, reason: 'a word more');
      final e = (await tester.runAsync(store.waiting))!.single;
      expect(
        (e.kind, e.editionId, e.place, e.baseText, e.verified, e.print),
        (hadithTextKind, edition, 'muslim:1', stored, true, 'Print One, 1999'),
      );
      await menu(tester, 'Undo my correction');
      expect(find.byKey(const ValueKey('hw_muslim:1#5')), findsNothing);
      expect(find.text('Verified'), findsNothing);
    });

    testWidgets('the page is corrected; the text as it is is verified and counted in Progress', (tester) async {
      await tester.runAsync(() async => Edits.current = await Edits.open(db, store));
      await pump(tester, screen());
      await menu(tester, 'Correct the page number');
      // beside the volume there is room for a short label only
      final label = tester.renderObject<RenderParagraph>(find.text('Starting page'));
      expect(label.didExceedMaxLines, isFalse);
      await tester.enterText(find.byKey(const ValueKey('page_field')), '11');
      await settle(tester);
      await tester.tap(find.byKey(const ValueKey('page_save')));
      await settle(tester);
      expect(find.text('vol. 1, p. 11'), findsOneWidget);
      expect(find.text('1:11'), findsOneWidget, reason: 'in the list of numbers too');
      await menu(tester, 'Verified against the print');
      await tester.tap(find.text('OK'));
      await settle(tester);
      expect(find.text('Verified'), findsOneWidget);

      await pump(tester, ProgressScreen(content: content));
      expect(find.text('Verified 1 of 1 hadith\n1 on this phone, not yet in the app\'s text'), findsOneWidget);
      await tester.tap(find.byKey(const ValueKey('progress_hadith_muslim')));
      await settle(tester);
      await tester.tap(find.byKey(const ValueKey('progress_hadith_muslim:1')));
      await settle(tester);
      expect(find.byType(HadithScreen), findsOneWidget);
    });

    testWidgets('without an edits store there is no menu', (tester) async {
      await pump(tester, screen());
      expect(find.byIcon(Icons.more_vert), findsNothing);
      expect(find.text('vol. 1, p. 12'), findsOneWidget);
    });
  });
}
