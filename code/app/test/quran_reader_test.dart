/// The open Quran follows Settings: the view, the mushaf (quran_open.dart). Texts are made up.
library;

import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:mushaf_study/src/content.dart';
import 'package:mushaf_study/src/contextual/quran_open.dart';
import 'package:mushaf_study/src/mushaf.dart';
import 'package:mushaf_study/src/mushaf_choice/edition.dart';
import 'package:mushaf_study/src/settings.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:sqflite_common_ffi/sqflite_ffi.dart';

import 'contextual_test.dart' as base;

/// The Contextual view's data (Madinah: page 1 is surah 1, page 2 is 2:1-5, page 3 is 2:6-10; IndoPak: page 3 from
/// 2:4; rukus 1:1-7, 2:1-5, 2:6-10), with the lines the pages need.
Future<Database> makeDb() async {
  final db = await base.makeDb();
  await db.execute(
    'CREATE TABLE mushaf_line (mushaf_id TEXT, page INT, line INT, line_type TEXT, is_centered INT, surah_no INT, '
    'first_word_id INT, last_word_id INT)',
  );
  for (final m in ['madinah', 'indopak']) {
    for (var p = 1; p <= 3; p++) {
      await db.insert('mushaf_line', {'mushaf_id': m, 'page': p, 'line': 1, 'line_type': 'ayah', 'is_centered': 1});
    }
  }
  await db.execute('UPDATE mushaf_word SET glyph = text');
  await db.execute('CREATE TABLE surah (surah_no INTEGER PRIMARY KEY)');
  for (final s in base.surahs) {
    await db.insert('surah', {'surah_no': s.id});
  }
  return db;
}

void main() {
  late Database db;
  late Settings settings;
  late Content content;
  final navigator = GlobalKey<NavigatorState>();

  setUp(() async {
    SharedPreferences.setMockInitialValues({});
    settings = await Settings.load();
    db = await makeDb();
    content = await Content.forTest(db, await SharedPreferences.getInstance(), base.surahs);
  });
  tearDown(() => db.close());

  Future<void> settle(WidgetTester tester) async {
    for (var i = 0; i < 4; i++) {
      await tester.runAsync(() => Future<void>.delayed(const Duration(milliseconds: 30)));
      await tester.pump();
      await tester.pump(const Duration(milliseconds: 400));
    }
  }

  Future<void> open(WidgetTester tester, Future<void> Function(BuildContext context) how) async {
    await tester.pumpWidget(
      SettingsScope(
        settings: settings,
        child: MaterialApp(
          navigatorKey: navigator,
          theme: themeFor(Palette.light, Brightness.light),
          home: Builder(
            builder: (context) => TextButton(onPressed: () => how(context), child: const Text('open')),
          ),
        ),
      ),
    );
    await tester.tap(find.text('open'));
    await settle(tester);
  }

  /// Goes to Settings, changes them there, and comes back.
  Future<void> change(WidgetTester tester, void Function() set) async {
    navigator.currentState!.push(MaterialPageRoute<void>(builder: (_) => const Scaffold(body: Text('settings'))));
    await settle(tester);
    set();
    await settle(tester);
    navigator.currentState!.pop();
    await settle(tester);
  }

  int page(WidgetTester tester) =>
      int.parse(tester.widget<Text>(find.byKey(const ValueKey('mushaf_place'))).data!.split('Page ').last);
  String ruku(WidgetTester tester) =>
      tester.widget<Text>(find.byKey(const ValueKey('cx_title'))).data!.split(' \u00B7 ').first;

  testWidgets('from pages to rukus and back in Settings: the view changes, the place stays', (tester) async {
    await open(tester, (c) => openQuran(c, content, page: 3));
    expect(page(tester), 3);
    await change(tester, () => settings.readingView = ReadingView.contextual);
    expect(find.byType(MushafScreen), findsNothing);
    expect(ruku(tester), 'Ruku 3', reason: 'page 3 begins with 2:6');
    await change(tester, () => settings.readingView = ReadingView.page);
    expect(page(tester), 3);
    // Moved on in the other view, it changes back to where the reader got.
    await change(tester, () => settings.readingView = ReadingView.contextual);
    await tester.ensureVisible(find.byKey(const ValueKey('cx_prev')));
    await settle(tester);
    await tester.tap(find.byKey(const ValueKey('cx_prev')));
    await settle(tester);
    expect(ruku(tester), 'Ruku 2');
    await change(tester, () => settings.readingView = ReadingView.page);
    expect(page(tester), 2);
    // Back leaves the Quran in one step, whatever was changed.
    navigator.currentState!.pop();
    await settle(tester);
    expect(find.text('open'), findsOneWidget);
  });

  testWidgets('a Quran opened ruku by ruku changes to pages too', (tester) async {
    settings.readingView = ReadingView.contextual;
    await open(tester, (c) => openContinue(c, content, const ContinueUnit('ruku:3', 'Ruku 3')));
    expect(ruku(tester), 'Ruku 3');
    await change(tester, () => settings.readingView = ReadingView.page);
    expect(page(tester), 3);
  });

  testWidgets('another mushaf in Settings: its page of the same verse', (tester) async {
    await open(tester, (c) => openQuran(c, content, page: 2, surah: 2, ayah: 4, mark: true));
    expect(page(tester), 2);
    await change(tester, () => settings.mushaf = MushafEdition.indopak);
    expect(tester.widget<MushafScreen>(find.byType(MushafScreen)).edition, MushafEdition.indopak);
    expect(page(tester), 3, reason: '2:4 is on page 3 of the IndoPak mushaf');
    await change(tester, () => settings.mushaf = MushafEdition.madinah);
    expect(page(tester), 2);
  });

  testWidgets('a page that begins inside a verse: the first verse that starts on it', (tester) async {
    await db.update('mushaf_word', {'page': 2}, where: "mushaf_id = 'madinah' AND text = 'w2.6'");
    await open(tester, (c) => openQuran(c, content, page: 3));
    await change(tester, () => settings.readingView = ReadingView.contextual);
    expect(ruku(tester), 'Ruku 3');
    await change(tester, () => settings.readingView = ReadingView.page);
    expect(page(tester), 3, reason: 'not page 2, where 2:6 starts');
  });

  testWidgets('another setting leaves the open Quran as it is', (tester) async {
    await open(tester, (c) => openQuran(c, content, page: 2));
    final before = tester.state(find.byType(MushafScreen));
    await change(tester, () => settings.arabicSize = 40);
    expect(tester.state(find.byType(MushafScreen)), same(before));
  });
}
