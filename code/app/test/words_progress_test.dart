import 'dart:io';

import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:mushaf_study/src/content.dart';
import 'package:mushaf_study/src/edits/overlay.dart';
import 'package:mushaf_study/src/edits/store.dart';
import 'package:mushaf_study/src/settings.dart';
import 'package:mushaf_study/src/verse.dart';
import 'package:mushaf_study/src/words/progress.dart';
import 'package:path/path.dart' as p;
import 'package:shared_preferences/shared_preferences.dart';
import 'package:sqflite_common_ffi/sqflite_ffi.dart';

import 'edits_screens_test.dart' show addVerification;
import 'mushaf_choice_test.dart' as base;
import 'notes_test.dart' as notes;

const tr = translationKind;

/// The build's word matches: (edition, surah, ayah, kind, first word id, last word id).
Future<void> addMatches(Database db, List<(String, int, int, String, int?, int?)> rows) async {
  await db.execute(
    'CREATE TABLE IF NOT EXISTS word_match (edition_id TEXT, surah_no INT, ayah_no INT, seq INT, kind TEXT, '
    'first_word_id INT, last_word_id INT, "start" INT, "end" INT)',
  );
  var seq = 0;
  for (final (e, s, a, kind, f, l) in rows) {
    await db.insert('word_match', {
      'edition_id': e,
      'surah_no': s,
      'ayah_no': a,
      'seq': ++seq,
      'kind': kind,
      'first_word_id': f,
      'last_word_id': l,
      'start': 0,
      'end': 1,
    });
  }
}

void main() {
  late Directory dir;
  late Database db;
  late EditsStore store;
  late Settings settings;
  late Content content;

  // The test database (notes_test): en.a1 (with 3 notes), en.a2 (en.a1's notes), en.b; 1:1 and
  // 1:2 have one word each, 2:1 has two (word ids 5 and 6).
  setUp(() async {
    SharedPreferences.setMockInitialValues({});
    settings = await Settings.load();
    dir = await Directory.systemTemp.createTemp('words_progress_test');
    db = await notes.makeDb();
    content = await Content.forTest(db, await SharedPreferences.getInstance(), base.surahs);
    store = await EditsStore.open(p.join(dir.path, 'edits.sqlite'), factory: databaseFactoryFfiNoIsolate);
    await addMatches(db, [('en.b', 2, 1, 'match', 5, 5), ('en.b', 2, 1, 'added', null, null)]);
    // The build's text carries the tags its word_match rows come from.
    await db.update('quran_translation_text', {
      'text': '<w n="1">bee</w> 2:1',
    }, where: "edition_id = 'en.b' AND surah_no = 2");
    await addVerification(db, [('en.b', 2, 1, '', 'Print B'), ('en.a1', 1, 2, '1', 'Print A')]);
    await store.save(tr, 'en.b', '1:1', base: 'bee 1:1', text: '<w n="1">bee</w> 1:1');
    await store.save(tr, 'en.a1', '1:1', base: 'one[^1] two.[^1-A]', text: 'one[^1] two![^1-A]');
  });
  tearDown(() async {
    Edits.current = Edits.none;
    await store.close();
    await db.close();
    await dir.delete(recursive: true);
  });

  test('progress counts the app\'s matches and verifications with the reader\'s waiting edits', () async {
    final list = await loadProgress(db, await Edits.open(db, store));
    expect([for (final x in list) x.info.id], ['en.a1', 'en.b', 'en.a2'], reason: 'those with progress first');
    final b = list[1];
    expect(
      [for (final a in b.places) (a.surah, a.ayah, a.matched, a.words, a.verified, a.waiting)],
      [(1, 1, 1, 1, false, true), (2, 1, 1, 2, true, false)],
    );
    expect((b.started, b.complete, b.verified, b.ayahs, b.waiting), (2, 1, 1, 2, 1));
    expect(
      progressSummary(b),
      'Words matched in 2 ayahs, 1 complete\nVerified 1 of 2 ayahs\n1 on this phone, not yet in the app\'s text',
    );
    final a1 = list[0];
    expect((a1.places.single.matched, a1.places.single.waiting, a1.notes, a1.notesVerified), (0, true, 3, 1));
    expect(
      (list[2].notes, list[2].notesVerified, list[2].places.length),
      (3, 1, 0),
      reason: 'en.a2 shows en.a1\'s notes',
    );
  });

  test('a waiting correction without tags takes the build\'s matches and verification away', () async {
    await store.save(tr, 'en.b', '2:1', base: '<w n="1">bee</w> 2:1', text: 'bee two');
    final b = (await loadProgress(db, await Edits.open(db, store))).firstWhere((x) => x.info.id == 'en.b');
    final at = b.places.firstWhere((a) => a.surah == 2);
    expect((at.matched, at.verified, at.waiting), (0, false, true));
    expect(ayahSummary(at), 'on this phone');
  });

  test('one ayah or note is counted as one, not "1 ayahs"', () async {
    final list = await loadProgress(db, await Edits.open(db, store));
    final one = EditionProgress(list.first.info, ayahs: 1, notes: 1)
      ..places.add(AyahProgress(1, 1, words: 1)..matched = 1)
      ..notesVerified = 1;
    expect(progressSummary(one), 'Words matched in 1 ayah, 1 complete\nVerified 0 of 1 ayah and 1 of 1 note');
  });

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
    await tester.pumpAndSettle();
  }

  testWidgets('the Verse screen shows "Words 1/1" beside a matched translation, nothing beside the rest', (
    tester,
  ) async {
    Edits.current = await Edits.open(db, store);
    settings.verseTranslations = ['en.b', 'en.a2'];
    await pump(tester, VerseScreen(content: content, surah: 1, ayah: 1));
    expect(find.byKey(const ValueKey('words_badge')), findsOneWidget);
    expect(find.text('Words 1/1'), findsOneWidget);
    await tester.tap(find.byKey(const ValueKey('words_badge')));
    await tester.pump();
    expect(find.text('1 of 1 Arabic words matched · on this phone, not yet in the app\'s text'), findsOneWidget);
  });

  testWidgets('the Progress row opens each translation\'s progress; an ayah opens the Verse screen', (tester) async {
    Edits.current = await Edits.open(db, store);
    settings.verseTranslations = ['en.b'];
    await pump(tester, Scaffold(body: ProgressTile(content: content)));
    await tester.tap(find.byKey(const ValueKey('progress_tile')));
    await tester.pumpAndSettle();
    expect(find.textContaining('Words matched in 2 ayahs, 1 complete'), findsOneWidget);
    await tester.tap(find.byKey(const ValueKey('progress_en.b')));
    await tester.pumpAndSettle();
    expect(find.text('words 1/2 · verified'), findsOneWidget);
    await tester.tap(find.byKey(const ValueKey('progress_en.b_2:1')));
    await tester.pumpAndSettle();
    expect(find.byType(VerseScreen), findsOneWidget);
    expect(find.text('Words 1/2'), findsOneWidget, reason: 'the build\'s matching, only part of the ayah');
  });
}
