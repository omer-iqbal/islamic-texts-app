import 'dart:io';

import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:mushaf_study/src/content.dart';
import 'package:mushaf_study/src/mushaf_choice/edition.dart';
import 'package:mushaf_study/src/nav_bar.dart';
import 'package:mushaf_study/src/page_bar.dart';
import 'package:mushaf_study/src/settings.dart';
import 'package:mushaf_study/src/study/entry.dart';
import 'package:mushaf_study/src/study/home_section.dart';
import 'package:mushaf_study/src/study/intervals.dart';
import 'package:mushaf_study/src/study/layout.dart';
import 'package:mushaf_study/src/study/log_screen.dart';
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

import 'mushaf_choice_test.dart' as mushafs;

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
  late Database db;
  late Content content;
  late Settings settings;

  setUp(() async {
    dir = await Directory.systemTemp.createTemp('study_screens_test');
    // No isolate: database calls complete inside the widget tests' fake time.
    store = await StudyStore.open(p.join(dir.path, 'study.sqlite'), factory: databaseFactoryFfiNoIsolate);
    now = DateTime(2026, 12, 12, 9);
    // The app around the screens: its bar at the foot shows once there is a content, and Settings.
    SharedPreferences.setMockInitialValues({'context_translations': <String>[]});
    settings = await Settings.load();
    db = await mushafs.makeDb();
    content = await Content.forTest(db, await SharedPreferences.getInstance(), mushafs.surahs);
    opened = [];
    openedUnits = [];
    env = StudyEnv(
      store: store,
      layout: layout,
      surahs: surahs,
      clock: () => now,
      // A stand-in for the mushaf: the page number, and what the plan adds to the top bar.
      openPage: (context, {required page, ayah, bar}) {
        opened.add((page, ayah));
        return Navigator.of(context).push(
          MaterialPageRoute<void>(
            builder: (c) => Scaffold(
              appBar: PageBar(title: const Text('mushaf'), end: bar?.call(c, page)),
              body: Text('mushaf page $page'),
            ),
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
                appBar: PageBar(title: const Text('rukus'), end: bar(c, unit.$1, unit.$2)),
                body: TextButton(
                  key: const ValueKey('next_ruku'),
                  onPressed: () => setState(() => unit = rukuRange(layout.ayahs, unit.$2 + 1)),
                  child: Text('ruku ${unit.$1}-${unit.$2}'),
                ),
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
    await db.close();
    await dir.delete(recursive: true);
  });

  Future<void> pumpApp(WidgetTester tester, Widget home) async {
    // A tall phone: every form field and list row is built without scrolling.
    tester.view.physicalSize = const Size(400, 1400);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.reset);
    // Right to left around everything, as in app.dart: dialogs and menus not wrapped LTR show it.
    final navigator = GlobalKey<NavigatorState>();
    final routes = TopRoute();
    await tester.pumpWidget(
      MaterialApp(
        navigatorKey: navigator,
        navigatorObservers: [routes],
        theme: themeFor(Palette.light, Brightness.light),
        builder: (context, child) => SettingsScope(
          settings: settings,
          child: Directionality(
            textDirection: TextDirection.rtl,
            child: WithNavBar(
              navigator: navigator,
              routes: routes,
              content: ValueNotifier<Content?>(content),
              child: child!,
            ),
          ),
        ),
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

  /// Easy or Hard: behind a long press on Done, in the bar at the foot.
  Future<void> rate(WidgetTester tester, String rating) async {
    await tester.longPress(find.byKey(const ValueKey('rate_done')));
    await tester.pumpAndSettle();
    await tapAndSettle(tester, find.byKey(ValueKey('rate_$rating')));
  }

  /// The menu at the end of the top bar while reading.
  Future<void> openMenu(WidgetTester tester) => tapAndSettle(tester, find.byKey(const ValueKey('reading_menu')));
  Future<void> closeMenu(WidgetTester tester) async {
    await tester.tapAt(const Offset(5, 1000));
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
    settings.mushaf = MushafEdition.indopak;
    expect(content.edition, MushafEdition.indopak);
    final screen = studyMushafScreen(content, page: 3);
    expect((screen.page, screen.edition), (3, MushafEdition.madinah));
  });

  testWidgets('a new plan opens on its first day', (tester) async {
    await createPlan(tester);
    expect(find.byKey(const ValueKey('plan_body')), findsOneWidget);
    expect(find.byKey(const ValueKey('today_1:1')), findsOneWidget);
    expect(find.text('First 1–5'), findsOneWidget);
    expect(find.textContaining('0 of 20 days read'), findsOneWidget);
    // Back on the list, the plan shows today's reading.
    await tapAndSettle(tester, find.byKey(const ValueKey('back')));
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
    await openMenu(tester);
    expect(find.textContaining('First 1–5\np. 1 · ends on this page'), findsOneWidget);
    await closeMenu(tester);
    await rate(tester, 'hard');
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
    await openMenu(tester);
    expect(find.textContaining('Ahead: First 6–10'), findsOneWidget);
    await closeMenu(tester);
    await rate(tester, 'easy');
    // Rating it opened the next one at once.
    await openMenu(tester);
    expect(find.textContaining('Ahead: First 11–15'), findsOneWidget);
    await closeMenu(tester);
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
    await openMenu(tester);
    expect(find.textContaining('Ahead: First 11–15'), findsOneWidget);
    await closeMenu(tester);
    await tapAndSettle(tester, find.byKey(const ValueKey('rate_done')));
    // Back on the list: day 3's section is read today, and today's own reading is still first.
    await tester.drag(find.byKey(const ValueKey('schedule_list')), const Offset(0, 400));
    await tester.pumpAndSettle();
    expect(find.descendant(of: day3, matching: find.byIcon(Icons.check)), findsOneWidget);
    expect(find.descendant(of: day3, matching: find.text('Day 1')), findsOneWidget);
    await tapAndSettle(tester, find.byKey(const ValueKey('back')));
    expect(find.byKey(const ValueKey('today_1:1')), findsOneWidget);
    expect(find.textContaining('1 day ahead'), findsNothing, reason: "today's own share is still unread");
  });

  testWidgets('day by day: a read day shows its rating, which can be changed or taken back', (tester) async {
    await createPlan(tester);
    await tapAndSettle(tester, find.byKey(const ValueKey('today_1:1')));
    await rate(tester, 'easy');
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

  testWidgets('daily progress: a chart and a table of the pages reviewed by each day', (tester) async {
    await createPlan(tester);
    await tapAndSettle(tester, find.byKey(const ValueKey('plan_report')));
    expect(find.textContaining('Nothing is rated yet'), findsOneWidget);
    await tapAndSettle(tester, find.byKey(const ValueKey('back')));
    final plan = (await store.plans()).single.id;
    // Two days, one without a rating between them: a page easy, one hard; then the easy one is done.
    for (final (i, (at, key, rating)) in [
      ('2026-12-09', '1:1-1:5', 'easy'),
      ('2026-12-09', '1:6-1:10', 'hard'),
      ('2026-12-11', '1:1-1:5', 'done'),
    ].indexed) {
      await store.db.insert('review_log', {
        'id': '$i',
        'plan_id': plan,
        'target_key': key,
        'reviewed_at': DateTime.parse('$at 10:0$i').toUtc().toIso8601String(),
        'rating': rating,
        'interval_days': 1,
        'device_id': 'd',
      });
    }
    await tapAndSettle(tester, find.byKey(const ValueKey('plan_report')));
    // The headings stand apart: on the phone "Pages done" and "Pages easy" touched.
    final heads = [
      for (final h in ['Date', 'Total pages reviewed', 'Pages done', 'Pages easy', 'Pages difficult'])
        tester.getRect(find.text(h)),
    ];
    for (var h = 1; h < heads.length; h++) {
      expect(heads[h].left - heads[h - 1].right, greaterThanOrEqualTo(8));
    }
    List<String> row(String day) => [
      for (final t in tester.widgetList<Text>(
        find.descendant(of: find.byKey(ValueKey('report_$day')), matching: find.byType(Text)),
      ))
        t.data!,
    ];
    expect(row('2026-12-09'), ['2026-12-09', '2.0', '0.0', '1.0', '1.0']);
    expect(row('2026-12-11'), ['2026-12-11', '2.0', '1.0', '0.0', '1.0']);
    expect(find.byKey(const ValueKey('report_2026-12-10')), findsNothing, reason: 'nothing was rated');
    expect(find.text('2026-12-11: 2.0 pages reviewed'), findsOneWidget);
    // The chart has every day up to today; a tap shows a day's numbers.
    for (final d in ['09', '10', '11', '12']) {
      expect(find.byKey(ValueKey('report_bar_2026-12-$d')), findsOneWidget);
    }
    double height(String day, String part) =>
        tester.getSize(find.byKey(ValueKey('report_part_2026-12-${day}_$part'))).height;
    expect(height('09', 'easy'), closeTo(height('09', 'hard'), 0.1), reason: 'a page each, the gap counted in');
    expect(height('10', 'easy'), height('09', 'easy'));
    expect(find.byKey(const ValueKey('report_part_2026-12-11_easy')), findsNothing);
    await tapAndSettle(tester, find.byKey(const ValueKey('report_bar_2026-12-10')));
    expect(find.text('2026-12-10: 2.0 pages reviewed'), findsOneWidget);
    expect(find.text('Easy 1.0'), findsOneWidget);
    expect(tester.takeException(), isNull);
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
    // A page read in the mushaf, logged from the bar at the foot.
    await tapAndSettle(tester, find.byKey(const ValueKey('log_open')));
    await tester.enterText(find.byKey(const ValueKey('log_page_number')), '2');
    await tapAndSettle(tester, find.byKey(const ValueKey('log_page_ok')));
    expect(opened.single, (2, null));
    expect(find.text('not read'), findsOneWidget);
    await tapAndSettle(tester, find.byKey(const ValueKey('log_page')));
    expect(find.text('read 1\u00D7'), findsOneWidget);
    await openMenu(tester);
    expect(find.text('p. 2: read once, last 2026-12-12'), findsOneWidget);
    await closeMenu(tester);
    tester.state<NavigatorState>(find.byType(Navigator)).pop();
    await tester.pumpAndSettle();
    expect(find.text('2 of 20 pages read · 3 readings logged'), findsOneWidget);
    await tapAndSettle(tester, find.byKey(const ValueKey('unlog_page:2_2026-12-12')));
    expect(find.text('1 of 20 pages read · 2 readings logged'), findsOneWidget);
    // On the plans list, the log shows its last reading.
    await tapAndSettle(tester, find.byKey(const ValueKey('back')));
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
          return Navigator.of(context).push(
            MaterialPageRoute<void>(
              builder: (c) => Scaffold(
                appBar: PageBar(title: const Text('mushaf'), end: bar?.call(c, page)),
              ),
            ),
          );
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
    expect(find.text('to 2'), findsOneWidget);
    expect(find.byKey(const ValueKey('rate_done')), findsNothing);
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
    expect(find.text('to 1:10'), findsOneWidget);
    expect(find.byKey(const ValueKey('rate_done')), findsNothing);
    await openMenu(tester);
    expect(find.byKey(const ValueKey('stop_here')), findsOneWidget);
    await closeMenu(tester);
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

  /// A second mushaf, 5 lines an ayah, so 3 ayahs a page; the pages opened in each are listed in [openedIn].
  StudyEnv withTwoMushafs(List<(String, int)> openedIn) {
    OpenPage opener(String m) => (context, {required page, ayah, bar}) {
      openedIn.add((m, page));
      return Navigator.of(context).push(
        MaterialPageRoute<void>(
          builder: (c) => Scaffold(
            appBar: PageBar(title: Text('mushaf $m'), end: bar?.call(c, page)),
          ),
        ),
      );
    };
    final other = QuranLayout([
      for (var i = 0; i < 100; i++) QuranAyah(1 + i ~/ 50, 1 + i % 50, (i + 1) * 5, 1 + i ~/ 5),
    ]);
    return StudyEnv(
      store: store,
      layout: layout,
      surahs: surahs,
      clock: () => now,
      openPage: opener('madinah'),
      openUnit: env.openUnit,
      translations: env.translations,
      loadMushaf: (m) async => (other, opener(m)),
    );
  }

  testWidgets('while reading, the plan changes to rukus or the other mushaf at the same place', (tester) async {
    settings.contextTranslations = ['en.sahih'];
    final openedIn = <(String, int)>[];
    env = withTwoMushafs(openedIn);
    final plan = await store.createQuranPlan(layout, name: 'Two a day', pagesPerDay: 2, startDate: now);
    final days = [for (final x in (await store.snapshot(plan.id, layout, now))!.sections) x.range];
    await pumpApp(tester, PlanScreen(env: env, planId: plan.id));
    expect(
      find.descendant(of: find.byKey(const ValueKey('plan_reading')), matching: find.text('Mushaf pages, Madinah')),
      findsOneWidget,
    );
    await tapAndSettle(tester, find.byKey(const ValueKey('today_1:1')));
    expect(openedIn, [('madinah', 1)]);
    Future<void> change(String to) async {
      await openMenu(tester);
      await tapAndSettle(tester, find.byKey(const ValueKey('how_you_read')));
      await tapAndSettle(tester, find.text(to));
      await tapAndSettle(tester, find.byKey(const ValueKey('reading_settings_ok')));
    }

    await change('Ruku by ruku');
    expect((openedUnits.single.$1, openedUnits.single.$3), (0, 'madinah'));
    expect(openedUnits.single.$2, ['en.sahih'], reason: 'with the translations ticked in Settings');
    expect(find.text('mushaf madinah', skipOffstage: false), findsNothing, reason: 'the page view is gone');
    await tapAndSettle(tester, find.byKey(const ValueKey('next_ruku')));
    await change('Mushaf pages');
    expect(openedIn.last, ('madinah', 2), reason: 'the second ruku, 1:6-1:10, begins on page 2');
    await change('IndoPak, 610 pages');
    expect(openedIn.last, ('indopak', 2), reason: '1:6 ends on page 2 of the other mushaf');
    expect(find.text('to 4'), findsOneWidget, reason: '1:10 is on its page 4');
    expect((await store.plan(plan.id))!.settings.mushaf, 'indopak');
    // One step back is the plan, which now counts the other mushaf's pages and keeps its days.
    await tapAndSettle(tester, find.byKey(const ValueKey('back')));
    expect(find.byKey(const ValueKey('plan_body')), findsOneWidget);
    expect(find.text('Mushaf pages, IndoPak'), findsOneWidget);
    expect(find.textContaining('p. 1–4'), findsOneWidget);
    final s = (await store.snapshot(plan.id, layout, now))!;
    expect([for (final x in s.sections) x.range], days);
    // And back again, from the plan.
    await tapAndSettle(tester, find.byKey(const ValueKey('plan_reading')));
    await tapAndSettle(tester, find.text('Madinah, 604 pages'));
    await tapAndSettle(tester, find.byKey(const ValueKey('reading_settings_ok')));
    expect(find.textContaining('p. 1–2'), findsOneWidget);
  });

  testWidgets('a plan cut strictly by pages asks to be cut again on the other mushaf', (tester) async {
    env = withTwoMushafs([]);
    final plan = await store.createQuranPlan(
      layout,
      name: 'Even',
      pagesPerDay: 2,
      division: Division.strict,
      startDate: now,
    );
    await pumpApp(tester, PlanScreen(env: env, planId: plan.id));
    Future<void> change(String to) async {
      await tapAndSettle(tester, find.byKey(const ValueKey('plan_reading')));
      await tapAndSettle(tester, find.text(to));
      await tapAndSettle(tester, find.byKey(const ValueKey('reading_settings_ok')));
    }

    await change('Ruku by ruku');
    expect(find.text('Re-plan what is left'), findsNothing, reason: 'the same mushaf');
    await change('IndoPak, 610 pages');
    expect(find.text('Re-plan what is left'), findsOneWidget);
    await tapAndSettle(tester, find.byKey(const ValueKey('replan_ok')));
    final s = (await store.snapshot(plan.id, layout, now))!;
    expect(s.sections.length, 10, reason: 'the end date is kept');
    // 5 lines an ayah: a day that ends at a page end of the other mushaf ends after every third ayah.
    expect([for (final x in s.sections.take(9)) (x.range.last + 1) % 3], everyElement(0));
  });

  testWidgets('reading on goes on after a change of view, once the reading is rated', (tester) async {
    env = withTwoMushafs([]);
    final plan = await store.createQuranPlan(layout, name: 'One a day', pagesPerDay: 1, startDate: now);
    final first = (await store.snapshot(plan.id, layout, now))!.today.single;
    await store.rateSection(plan.id, first, Rating.done, layout, now);
    await pumpApp(tester, PlanScreen(env: env, planId: plan.id));
    await tapAndSettle(tester, find.byKey(const ValueKey('read_on')));
    await openMenu(tester);
    await tapAndSettle(tester, find.byKey(const ValueKey('how_you_read')));
    await tapAndSettle(tester, find.text('Ruku by ruku'));
    await tapAndSettle(tester, find.byKey(const ValueKey('reading_settings_ok')));
    expect(find.text('ruku 5-9'), findsOneWidget);
    await tapAndSettle(tester, find.byKey(const ValueKey('rate_done')));
    expect(find.text('ruku 10-14'), findsOneWidget, reason: 'the next one opened');
  });

  testWidgets('a log reads ruku by ruku too; one with pages in it keeps its mushaf', (tester) async {
    env = withTwoMushafs([]);
    final plan = await store.createLogPlan(
      name: 'Log',
      settings: const PlanSettings(unit: StudyUnit.page),
      startDate: now,
    );
    await pumpApp(tester, LogPlanScreen(env: env, planId: plan.id));
    await tapAndSettle(tester, find.byKey(const ValueKey('plan_reading')));
    expect(find.byKey(const ValueKey('plan_mushaf')), findsOneWidget);
    await tapAndSettle(tester, find.text('Ruku by ruku'));
    await tapAndSettle(tester, find.byKey(const ValueKey('reading_settings_ok')));
    await tapAndSettle(tester, find.byKey(const ValueKey('log_open')));
    await tester.enterText(find.byKey(const ValueKey('log_page_number')), '2');
    await tapAndSettle(tester, find.byKey(const ValueKey('log_page_ok')));
    expect(find.text('ruku 5-9'), findsOneWidget);
    // It logs pages: which of the ruku's pages was read.
    await tapAndSettle(tester, find.byKey(const ValueKey('log_page')));
    await tapAndSettle(tester, find.byKey(const ValueKey('log_unit_page:2')));
    await tapAndSettle(tester, find.byKey(const ValueKey('back')));
    expect(find.text('1 of 20 pages read \u00B7 1 reading logged'), findsOneWidget);
    await tapAndSettle(tester, find.byKey(const ValueKey('plan_reading')));
    expect(find.byKey(const ValueKey('plan_mushaf')), findsNothing, reason: 'page 2 of which mushaf?');
  });

  testWidgets('Done waits in the bar at the foot for the last page of the passage', (tester) async {
    await store.createQuranPlan(layout, name: 'Two a day', pagesPerDay: 2, startDate: now);
    final plan = (await store.plans()).single;
    final s = (await store.snapshot(plan.id, layout, now))!;
    final x = s.today.single;
    expect(env.pageLabel(x.range.first, x.range.last), 'p. 1–2');
    Widget bar(int page) => Scaffold(
      appBar: PageBar(
        title: const Text('mushaf'),
        end: ReadingBar(env: env, reading: SectionReading(plan.id, x), page: page),
      ),
      body: const SizedBox.expand(key: ValueKey('the_page')),
    );
    await pumpApp(tester, bar(1));
    final room = tester.getSize(find.byKey(const ValueKey('the_page')));
    expect(find.byKey(const ValueKey('rate_done')), findsNothing);
    expect(find.byKey(const ValueKey('hard_ayah')), findsNothing, reason: 'Hard ayah was removed (2026-12-13)');
    await pumpApp(tester, bar(2));
    final done = tester.getRect(find.byKey(const ValueKey('rate_done')));
    expect(done.top, greaterThan(tester.getRect(find.byKey(const ValueKey('the_page'))).bottom), reason: 'under it');
    expect(tester.getSize(find.byKey(const ValueKey('the_page'))), room, reason: 'it takes no room from the page');
    // Who reaches for Search or Settings where they always are does not rate the reading.
    for (final (key, x) in [('nav_home', 1 / 6), ('nav_search', 1 / 2), ('nav_settings', 5 / 6)]) {
      final r = tester.getRect(find.byKey(ValueKey(key)));
      expect(400 * x, inInclusiveRange(r.left + 10, r.right - 10), reason: key);
    }
    // A long press lists Easy, Hard and Done over it, and rates nothing by itself.
    await tester.longPress(find.byKey(const ValueKey('rate_done')));
    await tester.pumpAndSettle();
    final tops = [
      for (final k in ['rate_easy', 'rate_hard', 'rate_done_too']) tester.getRect(find.byKey(ValueKey(k))),
    ];
    expect(tops[0].top < tops[1].top && tops[1].top < tops[2].top, isTrue);
    expect(tops[2].bottom, lessThan(done.top));
    expect(find.byKey(const ValueKey('rate_done')), findsOneWidget, reason: 'the button stays under its menu');
    await closeMenu(tester);
    expect(await store.ratings(plan.id), isEmpty);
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
                  appBar: PageBar(
                    title: const Text('mushaf'),
                    end: ReadingBar(env: env, reading: SectionReading(plan.id, x), page: 1),
                  ),
                ),
              ),
            ),
            child: const Text('go'),
          ),
        ),
      ),
    );
    await tapAndSettle(tester, find.byKey(const ValueKey('go')));
    await openMenu(tester);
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
        appBar: PageBar(
          title: const Text('mushaf'),
          end: ReadingBar(env: env, reading: SectionReading(plan.id, read), page: 1),
        ),
      ),
    );
    await openMenu(tester);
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
