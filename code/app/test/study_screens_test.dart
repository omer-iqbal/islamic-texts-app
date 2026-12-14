import 'dart:io';

import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:mushaf_study/src/content.dart';
import 'package:mushaf_study/src/mushaf_choice/edition.dart';
import 'package:mushaf_study/src/settings.dart';
import 'package:mushaf_study/src/study/entry.dart';
import 'package:mushaf_study/src/study/home_section.dart';
import 'package:mushaf_study/src/study/intervals.dart';
import 'package:mushaf_study/src/study/layout.dart';
import 'package:mushaf_study/src/study/new_plan_screen.dart';
import 'package:mushaf_study/src/study/plan_screen.dart';
import 'package:mushaf_study/src/study/plan_settings.dart';
import 'package:mushaf_study/src/study/plans_screen.dart';
import 'package:mushaf_study/src/study/quran_sections.dart';
import 'package:mushaf_study/src/study/reading_bar.dart';
import 'package:mushaf_study/src/study/store.dart';
import 'package:mushaf_study/src/study/study.dart';
import 'package:path/path.dart' as p;
import 'package:shared_preferences/shared_preferences.dart';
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
  late List<(int, List<String>?, String)> openedUnits;

  setUp(() async {
    dir = await Directory.systemTemp.createTemp('study_screens_test');
    // No isolate: database calls complete inside the widget tests' fake time.
    store = await StudyStore.open(p.join(dir.path, 'study.sqlite'), factory: databaseFactoryFfiNoIsolate);
    now = DateTime(2026, 12, 12, 9);
    opened = [];
    openedUnits = [];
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
      // A stand-in for the contextual view: one ruku at a time, and a button to the next.
      openUnit: (context, {required at, translations, mushaf = 'madinah', required bar}) {
        openedUnits.add((at, translations, mushaf));
        var unit = rukuRange(layout.ayahs, at);
        return Navigator.of(context).push(
          MaterialPageRoute<void>(
            builder: (_) => StatefulBuilder(
              builder: (c, setState) => Scaffold(
                body: TextButton(
                  key: const ValueKey('next_ruku'),
                  onPressed: () => setState(() => unit = rukuRange(layout.ayahs, unit.$2 + 1)),
                  child: Text('ruku ${unit.$1}-${unit.$2}'),
                ),
                bottomNavigationBar: bar(c, unit.$1, unit.$2),
              ),
            ),
          ),
        );
      },
      translations: () async => const [('en.sahih', 'Saheeh International (en)'), ('ur.maududi', 'Maududi (ur)')],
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
    // Right to left around everything, as in app.dart: dialogs and menus not wrapped LTR show it.
    await tester.pumpWidget(
      MaterialApp(
        theme: themeFor(Palette.light, Brightness.light),
        builder: (context, child) => Directionality(textDirection: TextDirection.rtl, child: child!),
        home: home,
      ),
    );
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
    await tapAndSettle(tester, find.byKey(const ValueKey('new_scheduled')));
    await tester.enterText(find.byKey(const ValueKey('plan_amount')), '1');
    await tester.pumpAndSettle();
    expect(find.textContaining('20 days, finishing 2026-12-31'), findsOneWidget);
    await tapAndSettle(tester, find.byKey(const ValueKey('plan_create')));
  }

  test('study opens the Madinah mushaf its pages count, whatever Settings chooses', () async {
    final db = await databaseFactoryFfiNoIsolate.openDatabase(inMemoryDatabasePath);
    await db.execute('CREATE TABLE surah (surah_no INTEGER PRIMARY KEY)');
    await db.execute('CREATE TABLE word (word_id INT, surah_no INT, ayah_no INT, word_position INT, kind TEXT)');
    await db.execute(
      'CREATE TABLE mushaf_word (mushaf_id TEXT, word_id INT, page INT, line INT, text TEXT, glyph TEXT)',
    );
    SharedPreferences.setMockInitialValues({'mushaf': 'indopak'});
    final content = await Content.forTest(db, await SharedPreferences.getInstance(), const []);
    expect(content.edition, MushafEdition.indopak);
    final screen = studyMushafScreen(content, page: 3);
    expect((screen.page, screen.edition), (3, MushafEdition.madinah));
    await db.close();
  });

  testWidgets('a new plan opens on its first day', (tester) async {
    await createPlan(tester);
    expect(find.byKey(const ValueKey('plan_body')), findsOneWidget);
    expect(find.byKey(const ValueKey('today_1:1')), findsOneWidget);
    expect(find.text('First 1–5'), findsOneWidget);
    expect(find.textContaining('0 of 20 days read'), findsOneWidget);
    // Back on the list, the plan shows today's reading.
    await tapAndSettle(tester, find.byKey(const ValueKey('close')));
    expect(find.textContaining('Today: First 1–5'), findsOneWidget);
  });

  testWidgets('archiving asks first, in left-to-right text, then leaves the list', (tester) async {
    await createPlan(tester);
    await tapAndSettle(tester, find.byKey(const ValueKey('plan_menu')));
    await tapAndSettle(tester, find.text('Archive'));
    // Found on the phone: unwrapped in the RTL app, it read '?Archive this plan'.
    expect(Directionality.of(tester.element(find.text('Archive this plan?'))), TextDirection.ltr);
    await tapAndSettle(tester, find.byKey(const ValueKey('archive_yes')));
    expect(await store.plans(), isEmpty);
    expect(find.byKey(const ValueKey('no_plans')), findsOneWidget);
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
    final list = tester.widget<ListView>(find.byKey(const ValueKey('schedule_list')));
    expect(list.childrenDelegate.estimatedChildCount, 20, reason: 'every day of the plan is listed');
    await tapAndSettle(tester, day3);
    expect(opened.single, (3, null));
    expect(find.textContaining('Ahead: First 11–15'), findsOneWidget);
    await tapAndSettle(tester, find.byKey(const ValueKey('rate_done')));
    // Back on the list: day 3's section is read today, and today's own reading is still first.
    await tester.drag(find.byKey(const ValueKey('schedule_list')), const Offset(0, 400));
    await tester.pumpAndSettle();
    expect(find.descendant(of: day3, matching: find.byIcon(Icons.check)), findsOneWidget);
    expect(find.descendant(of: day3, matching: find.text('Day 1')), findsOneWidget);
    await tapAndSettle(tester, find.byKey(const ValueKey('close')));
    expect(find.byKey(const ValueKey('today_1:1')), findsOneWidget);
    expect(find.textContaining('1 day ahead'), findsNothing, reason: "today's own share is still unread");
  });

  testWidgets('day by day: a read day shows its rating, which can be changed or taken back', (tester) async {
    await createPlan(tester);
    await tapAndSettle(tester, find.byKey(const ValueKey('today_1:1')));
    await tapAndSettle(tester, find.byKey(const ValueKey('rate_easy')));
    await tapAndSettle(tester, find.byKey(const ValueKey('plan_schedule')));
    final day1 = find.byKey(const ValueKey('sched_1:1'));
    expect(find.descendant(of: day1, matching: find.textContaining('· Easy')), findsOneWidget);
    await tapAndSettle(tester, find.byKey(const ValueKey('sched_menu_1:1')));
    expect(find.byKey(const ValueKey('rerate_easy')), findsNothing, reason: 'it is Easy now');
    await tapAndSettle(tester, find.byKey(const ValueKey('rerate_hard')));
    expect(find.descendant(of: day1, matching: find.textContaining('· Hard')), findsOneWidget);
    await tapAndSettle(tester, find.byKey(const ValueKey('sched_menu_1:1')));
    await tapAndSettle(tester, find.byKey(const ValueKey('rerate_unread')));
    expect(find.byKey(const ValueKey('sched_menu_1:1')), findsNothing);
    expect(find.descendant(of: day1, matching: find.textContaining('today')), findsOneWidget);
  });

  testWidgets('Home: one tile for each plan with work today; + makes a new plan', (tester) async {
    var plansOpened = 0;
    await pumpApp(
      tester,
      Scaffold(
        body: ListView(
          children: [StudyHomeSection(env: () async => env, openPlans: (_) async => plansOpened++)],
        ),
      ),
    );
    expect(find.text("Today's reading and reviews"), findsOneWidget, reason: 'no plans yet');
    await tapAndSettle(tester, find.byKey(const ValueKey('home_new_plan')));
    await tapAndSettle(tester, find.byKey(const ValueKey('new_scheduled')));
    await tester.enterText(find.byKey(const ValueKey('plan_amount')), '1');
    await tester.pumpAndSettle();
    await tapAndSettle(tester, find.byKey(const ValueKey('plan_create')));
    // The new plan opened; back on Home it has a tile for today.
    expect(find.byKey(const ValueKey('plan_schedule')), findsOneWidget);
    tester.state<NavigatorState>(find.byType(Navigator)).pop();
    await tester.pumpAndSettle();
    final tile = find.byKey(const ValueKey('home_today_Quran'));
    expect(find.descendant(of: tile, matching: find.textContaining('First 1')), findsOneWidget);
    await tapAndSettle(tester, tile);
    await tapAndSettle(tester, find.byKey(const ValueKey('today_1:1')));
    await tapAndSettle(tester, find.byKey(const ValueKey('rate_done')));
    tester.state<NavigatorState>(find.byType(Navigator)).pop();
    await tester.pumpAndSettle();
    expect(tile, findsNothing, reason: "today's reading is done");
    expect(find.text('Nothing more today'), findsOneWidget);
    await tapAndSettle(tester, find.text('Study plans'));
    expect(plansOpened, 1);
  });

  testWidgets('missed days: behind, then re-planned to keep the end date', (tester) async {
    await createPlan(tester);
    now = DateTime(2026, 12, 16, 9);
    env.changed();
    await tester.pumpAndSettle();
    expect(find.text('4 days behind'), findsOneWidget);
    await tapAndSettle(tester, find.byKey(const ValueKey('replan_open')));
    expect(find.text('1.3 pages a day, ends 2026-12-31'), findsOneWidget);
    expect(find.text('1.0 pages a day, ends 2027-01-04'), findsOneWidget, reason: 'keep the daily amount');
    await tapAndSettle(tester, find.byKey(const ValueKey('replan_ok')));
    expect(find.byKey(const ValueKey('behind')), findsNothing);
    expect(find.textContaining('0 of 16 days read · on schedule · ends 2026-12-31'), findsOneWidget);
  });

  testWidgets('a free-form log: read any page, log it, log it again, take one back', (tester) async {
    await pumpApp(tester, PlansScreen(env: env, backupTo: dir.path));
    await tapAndSettle(tester, find.byKey(const ValueKey('new_plan_button')));
    await tapAndSettle(tester, find.byKey(const ValueKey('new_log')));
    await tapAndSettle(tester, find.byKey(const ValueKey('log_create')));
    expect(find.byKey(const ValueKey('log_body')), findsOneWidget);
    expect(find.text('0 of 20 pages read · 0 readings logged'), findsOneWidget);
    // A page read elsewhere, logged twice.
    for (var i = 0; i < 2; i++) {
      await tapAndSettle(tester, find.byKey(const ValueKey('log_elsewhere')));
      await tester.enterText(find.byKey(const ValueKey('log_page_number')), '3');
      await tapAndSettle(tester, find.byKey(const ValueKey('log_page_ok')));
    }
    expect(find.text('1 of 20 pages read · 2 readings logged'), findsOneWidget);
    expect(find.text('read 2 times, last 2026-12-12'), findsNWidgets(2));
    // A page read in the mushaf, logged from the bar under it.
    await tapAndSettle(tester, find.byKey(const ValueKey('log_open')));
    await tester.enterText(find.byKey(const ValueKey('log_page_number')), '2');
    await tapAndSettle(tester, find.byKey(const ValueKey('log_page_ok')));
    expect(opened.single, (2, null));
    expect(find.text('p. 2: not read yet'), findsOneWidget);
    await tapAndSettle(tester, find.byKey(const ValueKey('log_page')));
    expect(find.text('p. 2: read once, last 2026-12-12'), findsOneWidget);
    tester.state<NavigatorState>(find.byType(Navigator)).pop();
    await tester.pumpAndSettle();
    expect(find.text('2 of 20 pages read · 3 readings logged'), findsOneWidget);
    await tapAndSettle(tester, find.byKey(const ValueKey('unlog_page:2_2026-12-12')));
    expect(find.text('1 of 20 pages read · 2 readings logged'), findsOneWidget);
    // On the plans list, the log shows its last reading.
    await tapAndSettle(tester, find.byKey(const ValueKey('close')));
    expect(find.textContaining('Reading log · 2 readings, last p. 3 on 2026-12-12'), findsOneWidget);
  });

  testWidgets('a plan that starts later: nothing to read yet, its days listed from its start', (tester) async {
    final plan = await store.createQuranPlan(layout, name: 'Ramadan', days: 20, startDate: DateTime(2026, 12, 20));
    await pumpApp(tester, PlanScreen(env: env, planId: plan.id));
    expect(find.byKey(const ValueKey('not_started')), findsOneWidget);
    expect(find.textContaining('Starts 2026-12-20 · 20 days · ends 2027-01-08'), findsOneWidget);
    expect(find.byKey(const ValueKey('read_on')), findsNothing);
    await tapAndSettle(tester, find.byKey(const ValueKey('plan_schedule')));
    expect(find.descendant(of: find.byKey(const ValueKey('sched_1:1')), matching: find.text('20 Dec')), findsOneWidget);
  });

  testWidgets('a plan in its own mushaf: days cut on its pages, which it opens whatever Settings says', (tester) async {
    // A second mushaf: 5 lines an ayah, so 3 ayahs a page.
    final other = QuranLayout([
      for (var i = 0; i < 100; i++) QuranAyah(1 + i ~/ 50, 1 + i % 50, (i + 1) * 5, 1 + i ~/ 5),
    ]);
    final openedIn = <(String, int)>[];
    env = StudyEnv(
      store: store,
      layout: layout,
      surahs: surahs,
      clock: () => now,
      openPage: env.openPage,
      openUnit: env.openUnit,
      loadMushaf: (m) async => (
        other,
        (context, {required page, ayah, bar}) {
          openedIn.add((m, page));
          return Navigator.of(context)
              .push(MaterialPageRoute<void>(builder: (c) => Scaffold(bottomNavigationBar: bar?.call(c, page))));
        },
      ),
    );
    await pumpApp(tester, PlansScreen(env: env, backupTo: dir.path));
    await tapAndSettle(tester, find.byKey(const ValueKey('new_plan_button')));
    await tapAndSettle(tester, find.byKey(const ValueKey('new_scheduled')));
    expect(find.textContaining('10 days'), findsOneWidget, reason: 'Madinah: 20 pages, 2 a day');
    await tapAndSettle(tester, find.text('IndoPak, 610 pages'));
    expect(find.textContaining('17 days'), findsOneWidget, reason: 'the other mushaf: 33 pages');
    await tapAndSettle(tester, find.byKey(const ValueKey('plan_create')));
    final plan = (await store.plans()).single;
    expect((plan.settings.mushaf, plan.days), ('indopak', 17));
    await tapAndSettle(tester, find.byKey(const ValueKey('today_1:1')));
    expect(openedIn.single, ('indopak', 1));
    expect(opened, isEmpty, reason: 'not the Madinah mushaf');
    // Its first day is 2 of its pages, 1:1-1:6: rating waits for page 2.
    expect(find.text('Keep reading: rate it on p. 2'), findsOneWidget);
    // Read ruku by ruku, it keeps its mushaf's script too.
    tester.state<NavigatorState>(find.byType(Navigator)).pop();
    await tester.pumpAndSettle();
    await store.setSettings(plan.id, plan.settings.copyWith(view: 'contextual'));
    env.changed();
    await tester.pumpAndSettle();
    await tapAndSettle(tester, find.byKey(const ValueKey('today_1:1')));
    expect(openedUnits.single.$3, 'indopak');
  });

  testWidgets('a plan that reads ruku by ruku, with its own translations, rates after its last ruku', (tester) async {
    await pumpApp(tester, PlansScreen(env: env, backupTo: dir.path));
    await tapAndSettle(tester, find.byKey(const ValueKey('new_plan_button')));
    await tapAndSettle(tester, find.byKey(const ValueKey('new_scheduled')));
    await tester.enterText(find.byKey(const ValueKey('plan_name')), 'Urdu');
    await tapAndSettle(tester, find.text('Ruku by ruku'));
    await tapAndSettle(tester, find.byKey(const ValueKey('plan_tr_ur.maududi')));
    await tapAndSettle(tester, find.byKey(const ValueKey('plan_create')));
    final plan = (await store.plans()).single;
    expect(plan.settings, const PlanSettings(view: 'contextual', translations: ['ur.maududi']));
    // Two pages a day: two rukus. The first has Stop here; the second, the ratings.
    await tapAndSettle(tester, find.byKey(const ValueKey('today_1:1')));
    expect(openedUnits.single.$1, 0);
    expect(openedUnits.single.$2, ['ur.maududi']);
    expect(openedUnits.single.$3, 'madinah');
    expect(opened, isEmpty, reason: 'not the mushaf');
    expect(find.text('Keep reading: rate it after First 10'), findsOneWidget);
    expect(find.byKey(const ValueKey('stop_here')), findsOneWidget);
    await tapAndSettle(tester, find.byKey(const ValueKey('next_ruku')));
    await tapAndSettle(tester, find.byKey(const ValueKey('rate_done')));
    final s = (await store.snapshot(plan.id, layout, now))!;
    expect(s.sections.first.isRead, isTrue);
    expect(s.sections.first.range.last, 9);
    // From the plan's menu, back to mushaf pages: this plan only, and the next reading opens the mushaf.
    await tapAndSettle(tester, find.byKey(const ValueKey('plan_menu')));
    // The menu is drawn outside the screen's LTR part: in the RTL app its '…' went to the front.
    expect(tester.widget<Text>(find.text('How you read…')).textDirection, TextDirection.ltr);
    await tapAndSettle(tester, find.text('How you read…'));
    await tapAndSettle(tester, find.text('Mushaf pages'));
    await tapAndSettle(tester, find.byKey(const ValueKey('reading_settings_ok')));
    expect((await store.plan(plan.id))!.settings, const PlanSettings());
    await tapAndSettle(tester, find.byKey(const ValueKey('read_on')));
    expect(opened.single.$1, 3);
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
    expect(find.byKey(const ValueKey('hard_ayah')), findsNothing, reason: 'Hard ayah was removed (2026-12-13)');
    await pumpApp(tester, bar(2));
    expect(find.byKey(const ValueKey('rate_later')), findsNothing);
    expect(find.byKey(const ValueKey('rate_done')), findsOneWidget);
  });

  testWidgets('Stop here: the part read is rated, the rest stays in today and comes next', (tester) async {
    await store.createQuranPlan(layout, name: 'Two a day', pagesPerDay: 2, startDate: now);
    final plan = (await store.plans()).single;
    final x = (await store.snapshot(plan.id, layout, now))!.today.single;
    await pumpApp(
      tester,
      Builder(
        builder: (context) => Scaffold(
          body: TextButton(
            key: const ValueKey('go'),
            onPressed: () => Navigator.of(context).push(
              MaterialPageRoute<void>(
                builder: (_) => Scaffold(
                  body: const SizedBox.shrink(),
                  bottomNavigationBar: ReadingBar(env: env, reading: SectionReading(plan.id, x), page: 1),
                ),
              ),
            ),
            child: const Text('go'),
          ),
        ),
      ),
    );
    await tapAndSettle(tester, find.byKey(const ValueKey('go')));
    await tapAndSettle(tester, find.byKey(const ValueKey('stop_here')));
    await tapAndSettle(tester, find.byKey(const ValueKey('stop_easy')));
    expect(find.byKey(const ValueKey('go')), findsOneWidget, reason: 'back from the mushaf');
    final s = (await store.snapshot(plan.id, layout, now))!;
    final read = s.sections.where((y) => y.isRead).single;
    expect(read.range.first, x.range.first);
    expect(layout.endPage(read.range.last), 1);
    expect(layout.startPage(read.range.last + 1), 2);
    expect(s.today.single.range, QuranSection(read.range.last + 1, x.range.last, x.lines - read.lines));
    expect((await store.ratings(plan.id)).values.single, (Rating.easy, 1));
    // Again, or on its last page: nothing to stop.
    await pumpApp(
      tester,
      Scaffold(
        bottomNavigationBar: ReadingBar(env: env, reading: SectionReading(plan.id, read), page: 1),
      ),
    );
    expect(find.byKey(const ValueKey('stop_here')), findsNothing);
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
