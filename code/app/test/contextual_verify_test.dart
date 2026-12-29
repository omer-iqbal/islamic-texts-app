/// Verifying and word matching from the ruku view (the user, 2026-12-26): each translation has the menu it
/// has on the Verse screen, and the end of a ruku verifies all of it in one go.
library;

import 'dart:io';

import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:mushaf_study/src/contextual/contextual_screen.dart';
import 'package:mushaf_study/src/contextual/divisions.dart';
import 'package:mushaf_study/src/edits/overlay.dart';
import 'package:mushaf_study/src/edits/store.dart';
import 'package:mushaf_study/src/settings.dart';
import 'package:path/path.dart' as p;
import 'package:shared_preferences/shared_preferences.dart';
import 'package:sqflite_common_ffi/sqflite_ffi.dart';

import 'contextual_test.dart' as base;

const tr = translationKind;

void main() {
  late Directory dir;
  late Database db;
  late EditsStore store;
  late Settings settings;
  late SqlContextSource source;
  late List<(int, int)> opened;

  // contextual_test: ruku 2 is 2:1-5; en.sahih, en.arberry and ur.x have every ayah, each ayah one word.
  setUp(() async {
    SharedPreferences.setMockInitialValues({});
    settings = await Settings.load();
    dir = await Directory.systemTemp.createTemp('contextual_verify_test');
    db = await base.makeDb();
    source = SqlContextSource(db, base.surahs);
    store = await EditsStore.open(p.join(dir.path, 'edits.sqlite'), factory: databaseFactoryFfiNoIsolate);
    await store.setVerifier(const Verifier('tester', 'A Tester'));
    opened = [];
  });
  tearDown(() async {
    Edits.current = Edits.none;
    await store.close();
    await db.close();
    await dir.delete(recursive: true);
  });

  // The databases are read for real (sqflite_ffi): let them answer, then draw.
  Future<void> settle(WidgetTester tester) async {
    for (var i = 0; i < 3; i++) {
      await tester.runAsync(() => Future<void>.delayed(const Duration(milliseconds: 40)));
      await tester.pumpAndSettle();
    }
  }

  Future<void> pump(WidgetTester tester, {bool editing = true}) async {
    if (editing) await tester.runAsync(() async => Edits.current = await Edits.open(db, store));
    tester.view.physicalSize = const Size(500, 1800);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.reset);
    final division = (await tester.runAsync(source.divisions))!.first;
    await tester.pumpWidget(
      SettingsScope(
        settings: settings,
        child: MaterialApp(
          theme: themeFor(Palette.light, Brightness.light),
          builder: (context, child) => Directionality(textDirection: TextDirection.rtl, child: child!),
          home: ContextualScreen(
            source: source,
            division: division,
            unit: 2,
            openVerse: (context, s, a, d) async {
              opened.add((s, a));
              return null;
            },
          ),
        ),
      ),
    );
    await settle(tester);
  }

  Future<void> tap(WidgetTester tester, Finder f) async {
    await tester.ensureVisible(f);
    await tester.pumpAndSettle();
    await tester.tap(f);
    await settle(tester);
  }

  Finder key(String k) => find.byKey(ValueKey(k));
  Finder menu(String edition, String ayah) => key('passage_menu_${tr}_${edition}_${ayah}_');
  Future<List<String>> verified(WidgetTester tester) async => [
    for (final e in (await tester.runAsync(store.waiting))!)
      if (e.verified) '${e.editionId} ${e.place} ${e.print}',
  ]..sort();

  Future<void> answerPrint(WidgetTester tester, String print) async {
    await tester.enterText(key('print_field'), print);
    await tap(tester, find.text('OK'));
  }

  testWidgets('one translation: the whole ruku is verified in one go, asking its printed copy once', (tester) async {
    await pump(tester);
    await tap(tester, key('verify_unit'));
    expect(tester.widget<Text>(key('verify_unit_title')).data, 'Ruku 2 · Second 1–5');
    expect(find.text('5 verses'), findsOneWidget);
    expect(tester.widget<CheckboxListTile>(key('verify_unit_en.sahih')).value, isTrue, reason: 'the only one');
    await tap(tester, key('verify_unit_ok'));
    await answerPrint(tester, 'S 1997');
    expect(key('print_field'), findsNothing, reason: 'asked once, not for each verse');
    expect(await verified(tester), [for (var a = 1; a <= 5; a++) 'en.sahih 2:$a S 1997']);
    expect(find.text('5 verses verified by A Tester against S 1997'), findsOneWidget);
    expect(find.text('Verified'), findsNWidgets(5), reason: 'a badge on each verse, none on the basmala');
    expect((key('verify_unit').evaluate().length, key('unit_verified').evaluate().length), (0, 1));
    expect(opened, isEmpty);
    // A slip of the finger is taken back in one tap.
    await tap(tester, find.text('Undo'));
    expect(await verified(tester), isEmpty);
    expect(key('verify_unit'), findsOneWidget);
  });

  testWidgets('the message about a verified ruku goes away by itself, with its Undo', (tester) async {
    await pump(tester);
    await tap(tester, key('verify_unit'));
    await tap(tester, key('verify_unit_ok'));
    await answerPrint(tester, 'S 1997');
    expect(find.text('Undo'), findsOneWidget);
    await tester.pump(const Duration(seconds: 7));
    await tester.pumpAndSettle();
    expect(find.text('Undo'), findsNothing);
    expect(await verified(tester), hasLength(5));
  });

  testWidgets('several translations: only those ticked, and only their verses that are left', (tester) async {
    settings.contextTranslations = const ['en.sahih', 'en.arberry', 'ur.x'];
    await tester.runAsync(() async {
      await store.setPrint('en.sahih', 'S 1997');
      await store.setPrint('en.arberry', 'A 1955');
    });
    await pump(tester);
    await tap(tester, menu('en.arberry', '2:3'));
    await tap(tester, find.text('Verified against the print'));
    expect(await verified(tester), ['en.arberry 2:3 A 1955']);
    await tap(tester, key('verify_unit'));
    expect(find.text('4 left of 5 verses'), findsOneWidget);
    expect(tester.widget<FilledButton>(key('verify_unit_ok')).onPressed, isNull, reason: 'none is ticked yet');
    await tap(tester, key('verify_unit_en.arberry'));
    await tap(tester, key('verify_unit_ok'));
    expect(await verified(tester), [for (var a = 1; a <= 5; a++) 'en.arberry 2:$a A 1955']);
    await tap(tester, key('verify_unit'));
    expect(tester.widget<CheckboxListTile>(key('verify_unit_en.arberry')).onChanged, isNull, reason: 'done');
    await tap(tester, find.text('Cancel'));
    expect(await verified(tester), hasLength(5));
  });

  testWidgets('the menu of a verse: its words are matched and its text edited here, and shown at once', (tester) async {
    settings.contextTranslations = const ['en.sahih', 'en.arberry'];
    await pump(tester);
    await tap(tester, menu('en.sahih', '2:4'));
    for (final item in ['Edit the text', 'Match words in all translations', 'Verified, all translations here']) {
      expect(find.text(item), findsOneWidget);
    }
    await tap(tester, find.text('Match words'));
    await tap(tester, key('match_ar_1'));
    expect(find.text('w2.4'), findsOneWidget);
    await tap(tester, key('match_en_0'));
    await tap(tester, key('match_save'));
    expect(find.text('Words 1/1'), findsOneWidget);
    await tap(tester, menu('en.sahih', '2:4'));
    await tap(tester, find.text('Edit the text'));
    await tester.enterText(key('editor_piece_0'), 'SAHIH 2:4');
    await tap(tester, key('editor_save'));
    expect(find.textContaining('SAHIH 2:4', findRichText: true), findsOneWidget);
    expect(find.text('Edited'), findsOneWidget);
    expect(opened, isEmpty, reason: 'the menu does not open the verse');
    await tap(tester, key('cx_arabic_2:4'));
    expect(opened, [(2, 4)]);
  });

  testWidgets('a tap in the margin beside the dots opens the menu, not the verse', (tester) async {
    await pump(tester);
    await tester.tapAt(
      tester.getCenter(find.descendant(of: menu('en.sahih', '2:2'), matching: find.byIcon(Icons.more_vert))) +
          const Offset(12, 0),
    );
    await settle(tester);
    expect(find.text('Edit the text'), findsOneWidget);
    expect(opened, isEmpty);
  });

  testWidgets('without a store for edits there is nothing to verify', (tester) async {
    await pump(tester, editing: false);
    expect(find.byIcon(Icons.more_vert), findsNothing);
    expect(key('verify_unit'), findsNothing);
    expect(key('cx_ayah_2:5'), findsOneWidget);
  });
}
