import 'dart:io';

import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:mushaf_study/src/content.dart';
import 'package:mushaf_study/src/settings.dart';
import 'package:mushaf_study/src/study/entry.dart';
import 'package:mushaf_study/src/study/layout.dart';
import 'package:mushaf_study/src/study/new_plan_screen.dart';
import 'package:mushaf_study/src/study/plans_screen.dart';
import 'package:mushaf_study/src/study/quran_sections.dart';
import 'package:mushaf_study/src/study/reading_bar.dart';
import 'package:mushaf_study/src/study/store.dart';
import 'package:mushaf_study/src/study/study.dart';
import 'package:path/path.dart' as p;
import 'package:sqflite_common_ffi/sqflite_ffi.dart';

/// 100 ayahs in two surahs of 50, 3 lines each: 5 ayahs a page, a ruku every 5 ayahs.
final layout = QuranLayout([for (var i = 0; i < 100; i++) QuranAyah(1 + i ~/ 50, 1 + i % 50, (i + 1) * 3, 1 + i ~/ 5)]);
const surahs = [Surah(1, 50, true, 1, 'A', 'First', 'The first'), Surah(2, 50, false, 11, 'B', 'Second', 'The second')];

void main() {
  late Directory dir;
  late StudyStore store;
  late StudyEnv env;
  late DateTime now;
  late List<(int, String?)> opened;

  setUp(() async {
    dir = await Directory.systemTemp.createTemp('study_screens_test');
    // No isolate: database calls complete inside the widget tests' fake time.
    store = await StudyStore.open(p.join(dir.path, 'study.sqlite'), factory: databaseFactoryFfiNoIsolate);
    now = DateTime(2026, 12, 12, 9);
    opened = [];
    env = StudyEnv(
      store: store,
      layout: layout,
      surahs: surahs,
      clock: () => now,
      // A stand-in for the mushaf: the page number and the study bar under it.
      openPage: (context, {required page, ayah, bar}) {
        opened.add((page, ayah));
        return Navigator.of(context).push(
          MaterialPageRoute<void>(
            builder: (c) => Scaffold(body: Text('mushaf page $page'), bottomNavigationBar: bar?.call(c, page)),
          ),
        );
      },
    );
  });
  tearDown(() async {
    await store.close();
    await dir.delete(recursive: true);
  });

  Future<void> pumpApp(WidgetTester tester, Widget home) async {
    // A tall phone: every form field and list row is built without scrolling.
    tester.view.physicalSize = const Size(400, 1400);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.reset);
    await tester.pumpWidget(MaterialApp(theme: themeFor(Palette.light, Brightness.light), home: home));
    await tester.pumpAndSettle();
  }

  Future<void> tapAndSettle(WidgetTester tester, Finder f) async {
    await tester.ensureVisible(f);
    await tester.pumpAndSettle();
    await tester.tap(f);
    await tester.pumpAndSettle();
  }

  Future<void> createPlan(WidgetTester tester) async {
    await pumpApp(tester, PlansScreen(env: env, backupTo: dir.path));
    expect(find.byKey(const ValueKey('no_plans')), findsOneWidget);
    await tapAndSettle(tester, find.byKey(const ValueKey('new_plan_button')));
    await tester.enterText(find.byKey(const ValueKey('plan_amount')), '1');
    await tester.pumpAndSettle();
    expect(find.textContaining('20 days, finishing 2026-12-31'), findsOneWidget);
    await tapAndSettle(tester, find.byKey(const ValueKey('plan_create')));
  }

  testWidgets('a new plan opens on its first day', (tester) async {
    await createPlan(tester);
    expect(find.byKey(const ValueKey('plan_body')), findsOneWidget);
    expect(find.byKey(const ValueKey('today_1:1')), findsOneWidget);
    expect(find.text('First 1–5'), findsOneWidget);
    expect(find.textContaining('Day 1 of 20'), findsOneWidget);
    // Back on the list, the plan shows today's reading.
    await tapAndSettle(tester, find.byKey(const ValueKey('close')));
    expect(find.textContaining('Today: First 1–5'), findsOneWidget);
  });

  testWidgets('the new-plan form refuses a bad pace or intervals', (tester) async {
    await pumpApp(tester, NewPlanScreen(env: env));
    await tester.enterText(find.byKey(const ValueKey('plan_amount')), '0');
    await tester.pumpAndSettle();
    expect(find.textContaining('a number above 0'), findsOneWidget);
    expect(tester.widget<FilledButton>(find.byKey(const ValueKey('plan_create'))).onPressed, isNull);
    await tester.enterText(find.byKey(const ValueKey('plan_amount')), '2');
    await tester.enterText(find.byKey(const ValueKey('plan_hard')), '3, x');
    await tester.pumpAndSettle();
    expect(find.textContaining('Hard intervals'), findsOneWidget);
    expect(parseDays('3, 7 14,30'), [3, 7, 14, 30]);
  });

  testWidgets('reading and rating Hard: today is done, and the passage is due 3 days later', (tester) async {
    await createPlan(tester);
    await tapAndSettle(tester, find.byKey(const ValueKey('today_1:1')));
    expect(opened.single, (1, null));
    expect(find.textContaining('First 1–5'), findsOneWidget);
    await tapAndSettle(tester, find.byKey(const ValueKey('rate_hard')));
    expect(find.byKey(const ValueKey('today_done')), findsOneWidget);
    now = DateTime(2026, 12, 15, 9);
    env.changed();
    await tester.pumpAndSettle();
    expect(find.byKey(const ValueKey('due_1:1-1:5')), findsOneWidget);
    expect(find.byKey(const ValueKey('today_1:6')), findsOneWidget, reason: 'the next section, then catching up');
  });

  testWidgets("read on: past today's share, one section after another, until going back", (tester) async {
    await createPlan(tester);
    expect(find.byKey(const ValueKey('read_on')), findsNothing, reason: "today's reading comes first");
    await tapAndSettle(tester, find.byKey(const ValueKey('today_1:1')));
    await tapAndSettle(tester, find.byKey(const ValueKey('rate_done')));
    expect(find.byKey(const ValueKey('today_done')), findsOneWidget);
    expect(find.textContaining('Next: First 6–10'), findsOneWidget);
    await tapAndSettle(tester, find.byKey(const ValueKey('read_on')));
    expect(find.textContaining('Ahead: First 6–10'), findsOneWidget);
    await tapAndSettle(tester, find.byKey(const ValueKey('rate_easy')));
    // Rating it opened the next one at once.
    expect(find.textContaining('Ahead: First 11–15'), findsOneWidget);
    expect(opened.map((o) => o.$1), [1, 2, 3]);
    tester.state<NavigatorState>(find.byType(Navigator)).pop();
    await tester.pumpAndSettle();
    expect(find.textContaining('Next: First 11–15'), findsOneWidget, reason: 'going back without rating stops');
    expect(find.textContaining('1 day ahead'), findsOneWidget);
    // Tomorrow's reading starts where reading on stopped.
    now = DateTime(2026, 12, 13, 9);
    env.changed();
    await tester.pumpAndSettle();
    expect(find.byKey(const ValueKey('today_1:11')), findsOneWidget);
  });

  testWidgets('the whole plan day by day: any day read now counts as that day', (tester) async {
    await createPlan(tester);
    await tapAndSettle(tester, find.byKey(const ValueKey('plan_schedule')));
    final day3 = find.byKey(const ValueKey('sched_1:11'));
    expect(find.text('Day 1'), findsOneWidget);
    expect(
      find.descendant(of: find.byKey(const ValueKey('sched_1:1')), matching: find.textContaining('today')),
      findsOneWidget,
    );
    expect(find.descendant(of: day3, matching: find.text('Day 3')), findsOneWidget);
    expect(find.descendant(of: day3, matching: find.text('14 Dec')), findsOneWidget);
    expect(find.descendant(of: day3, matching: find.textContaining('p. 3 ·')), findsOneWidget);
    expect(find.text('Day 20'), findsOneWidget, reason: 'every day of the plan is listed');
    await tapAndSettle(tester, day3);
    expect(opened.single, (3, null));
    expect(find.textContaining('Ahead: First 11–15'), findsOneWidget);
    await tapAndSettle(tester, find.byKey(const ValueKey('rate_done')));
    // Back on the list: day 3's section is read today, and today's own reading is still first.
    expect(find.descendant(of: day3, matching: find.byIcon(Icons.check)), findsOneWidget);
    expect(find.descendant(of: day3, matching: find.text('Day 1')), findsOneWidget);
    await tapAndSettle(tester, find.byKey(const ValueKey('close')));
    expect(find.byKey(const ValueKey('today_1:1')), findsOneWidget);
    expect(find.textContaining('1 day ahead'), findsNothing, reason: "today's own share is still unread");
  });

  testWidgets('the rating buttons wait for the last page of the passage', (tester) async {
    await store.createQuranPlan(layout, name: 'Two a day', pagesPerDay: 2, startDate: now);
    final plan = (await store.plans()).single;
    final s = (await store.snapshot(plan.id, layout, now))!;
    final x = s.today.single;
    expect(env.pageLabel(x.range.first, x.range.last), 'p. 1–2');
    Widget bar(int page) => Scaffold(
      body: const SizedBox.shrink(),
      bottomNavigationBar: ReadingBar(env: env, reading: SectionReading(plan.id, x), page: page),
    );
    await pumpApp(tester, bar(1));
    expect(find.byKey(const ValueKey('rate_later')), findsOneWidget);
    expect(find.byKey(const ValueKey('rate_done')), findsNothing);
    expect(find.byKey(const ValueKey('hard_ayah')), findsOneWidget);
    await pumpApp(tester, bar(2));
    expect(find.byKey(const ValueKey('rate_later')), findsNothing);
    expect(find.byKey(const ValueKey('rate_done')), findsOneWidget);
  });

  testWidgets('Hard on one ayah brings back its ruku with the ayah highlighted', (tester) async {
    await createPlan(tester);
    await tapAndSettle(tester, find.byKey(const ValueKey('today_1:1')));
    await tapAndSettle(tester, find.byKey(const ValueKey('hard_ayah')));
    expect(find.byKey(const ValueKey('hard_1:5')), findsOneWidget);
    await tapAndSettle(tester, find.byKey(const ValueKey('hard_1:3')));
    await tester.enterText(find.byKey(const ValueKey('hard_note')), 'which antecedent?');
    await tapAndSettle(tester, find.byKey(const ValueKey('hard_note_ok')));
    expect(find.textContaining('its ruku will come back'), findsOneWidget);
    await tapAndSettle(tester, find.byKey(const ValueKey('rate_done')));
    now = DateTime(2026, 12, 15, 9);
    env.changed();
    await tester.pumpAndSettle();
    expect(find.textContaining('hard: 3 (which antecedent?)'), findsOneWidget);
    await tapAndSettle(tester, find.byKey(const ValueKey('due_1:1-1:5')));
    expect(opened.last, (1, '1:3'), reason: 'the review opens on the hard ayah');
    expect(find.textContaining('Review: First 1–5'), findsOneWidget);
  });

  testWidgets('two detours: newest first, reordered, then ended', (tester) async {
    await createPlan(tester);
    Future<void> detour(String from, String to, String label) async {
      await tapAndSettle(tester, find.byKey(const ValueKey('add_detour')));
      await tester.enterText(find.byKey(const ValueKey('detour_from')), from);
      await tester.enterText(find.byKey(const ValueKey('detour_to')), to);
      await tester.enterText(find.byKey(const ValueKey('detour_label')), label);
      await tester.pumpAndSettle();
      await tapAndSettle(tester, find.byKey(const ValueKey('detour_ok')));
    }

    await detour('21', '30', 'with a friend');
    expect(find.byKey(const ValueKey('today_1:21')), findsOneWidget);
    expect(find.textContaining('detour: with a friend'), findsOneWidget);
    await detour('41', '45', 'Friday');
    expect(find.byKey(const ValueKey('today_1:41')), findsOneWidget, reason: 'the newest detour comes first');
    expect(find.byKey(const ValueKey('today_1:21')), findsNothing);
    await tapAndSettle(tester, find.byKey(const ValueKey('detour_up_1:21')));
    expect(find.byKey(const ValueKey('today_1:21')), findsOneWidget);
    expect(find.byKey(const ValueKey('today_1:41')), findsNothing);
    await tapAndSettle(tester, find.byKey(const ValueKey('detour_end_1:21')));
    await tapAndSettle(tester, find.byKey(const ValueKey('detour_end_1:41')));
    expect(find.byKey(const ValueKey('today_1:1')), findsOneWidget, reason: 'back to the plan');
  });

  testWidgets('a passage read outside the plan counts as read, and Hard brings it back', (tester) async {
    await createPlan(tester);
    await tapAndSettle(tester, find.byKey(const ValueKey('rate_passage')));
    await tester.enterText(find.byKey(const ValueKey('detour_from')), '1');
    await tester.enterText(find.byKey(const ValueKey('detour_to')), '5');
    await tester.pumpAndSettle();
    expect(find.byKey(const ValueKey('detour_label')), findsNothing);
    await tapAndSettle(tester, find.byKey(const ValueKey('passage_hard')));
    expect(find.byKey(const ValueKey('today_done')), findsOneWidget, reason: "it was today's reading");
    now = DateTime(2026, 12, 15, 9);
    env.changed();
    await tester.pumpAndSettle();
    expect(find.byKey(const ValueKey('due_1:1-1:5')), findsOneWidget);
  });

  testWidgets('pause and resume from the menu', (tester) async {
    await createPlan(tester);
    await tapAndSettle(tester, find.byKey(const ValueKey('plan_menu')));
    await tapAndSettle(tester, find.text('Pause'));
    expect(find.textContaining('Paused'), findsWidgets);
    expect(find.byKey(const ValueKey('today_1:1')), findsNothing);
    await tapAndSettle(tester, find.byKey(const ValueKey('plan_menu')));
    await tapAndSettle(tester, find.text('Resume'));
    expect(find.byKey(const ValueKey('today_1:1')), findsOneWidget);
  });

  testWidgets('backup writes a dated copy', (tester) async {
    await pumpApp(tester, PlansScreen(env: env, backupTo: dir.path));
    await tapAndSettle(tester, find.byKey(const ValueKey('study_backup')));
    expect(find.textContaining('study-2026-12-12.sqlite'), findsOneWidget);
    expect(File(p.join(dir.path, 'study-2026-12-12.sqlite')).existsSync(), isTrue);
  });

  testWidgets('restore: asks first, then replaces and goes back to Home', (tester) async {
    String? restored;
    Future<void> restore(String source, List<String> saved) async {
      restored = source;
      saved.add('/Download/study-2026-12-12-2.sqlite');
    }

    await tester.pumpWidget(
      MaterialApp(
        theme: themeFor(Palette.light, Brightness.light),
        home: Builder(
          builder: (context) => Scaffold(
            body: TextButton(
              key: const ValueKey('open'),
              onPressed: () => Navigator.of(context).push(
                MaterialPageRoute<void>(
                  builder: (_) => PlansScreen(
                    env: env,
                    backupTo: dir.path,
                    pickFile: () async => '/cache/picked.sqlite',
                    restore: restore,
                  ),
                ),
              ),
              child: const Text('home'),
            ),
          ),
        ),
      ),
    );
    await tapAndSettle(tester, find.byKey(const ValueKey('open')));
    await tapAndSettle(tester, find.byKey(const ValueKey('study_restore')));
    await tapAndSettle(tester, find.text('Cancel'));
    expect(restored, isNull);
    await tapAndSettle(tester, find.byKey(const ValueKey('study_restore')));
    await tapAndSettle(tester, find.byKey(const ValueKey('restore_yes')));
    expect(restored, '/cache/picked.sqlite');
    expect(find.byKey(const ValueKey('open')), findsOneWidget, reason: 'back on Home');
    expect(find.textContaining('What was here before is in /Download/study-2026-12-12-2.sqlite'), findsOneWidget);
  });

  testWidgets('Unfamiliar on a word: marks and unmarks', (tester) async {
    await pumpApp(
      tester,
      Scaffold(
        appBar: AppBar(
          actions: [UnfamiliarButton(wordKey: '2:255:3', store: Future.value(store))],
        ),
      ),
    );
    await tapAndSettle(tester, find.byKey(const ValueKey('unfamiliar')));
    expect(await store.marked('unfamiliar'), ['2:255:3']);
    await tapAndSettle(tester, find.byKey(const ValueKey('unfamiliar')));
    expect(await store.marked('unfamiliar'), isEmpty);
  });

  testWidgets('Unfamiliar stays hidden when there is no study file', (tester) async {
    await pumpApp(
      tester,
      Scaffold(
        appBar: AppBar(
          actions: [
            UnfamiliarButton(
              wordKey: '1:1:1',
              store: Future<StudyStore>.delayed(Duration.zero, () => throw StateError('no sqlite')),
            ),
          ],
        ),
      ),
    );
    expect(find.byKey(const ValueKey('unfamiliar')), findsNothing);
  });
}
