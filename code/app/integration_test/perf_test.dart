// Prototype pass criteria (plan 3.2), run on a phone in profile mode:
//
//   flutter drive --profile --driver=test_driver/perf_driver.dart \
//       --target=integration_test/perf_test.dart
//
// Frame timings per step go to build/perf.json; the app's own PERF lines
// (surah list since main, verse_open, word_open) are printed in the console.
import 'package:flutter_test/flutter_test.dart';
import 'package:integration_test/integration_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:mushaf_study/src/app.dart';
import 'package:mushaf_study/src/perf.dart';

Future<void> pumpUntil(WidgetTester tester, Finder finder, {Duration timeout = const Duration(seconds: 30)}) async {
  final end = DateTime.now().add(timeout);
  while (finder.evaluate().isEmpty) {
    if (DateTime.now().isAfter(end)) throw TestFailure('Timed out waiting for $finder');
    await tester.pump(const Duration(milliseconds: 50));
  }
}

Future<void> settle(WidgetTester tester) async {
  // pumpAndSettle with real time, so database futures can complete.
  for (var i = 0; i < 20; i++) {
    await tester.pump(const Duration(milliseconds: 50));
  }
  await tester.pumpAndSettle();
}

/// Swipes [n] pages forward (positive) or back (negative). In RTL the next
/// page comes from the left, so going forward is a swipe to the right.
Future<void> turn(WidgetTester tester, int n) async {
  for (var i = 0; i < n.abs(); i++) {
    await tester.fling(find.byKey(const ValueKey('pages')), Offset(n > 0 ? 500 : -500, 0), 2500);
    await settle(tester);
  }
}

Future<void> openPageBySearch(WidgetTester tester, String query, String firstWordKey) async {
  await tester.enterText(find.byKey(const ValueKey('search')), query);
  await tester.testTextInput.receiveAction(TextInputAction.go);
  await pumpUntil(tester, find.byKey(ValueKey('w_$firstWordKey')));
  await settle(tester);
}

Future<void> closeTop(WidgetTester tester) async {
  await tester.tap(find.byKey(const ValueKey('close')).last);
  await settle(tester);
}

void main() {
  final binding = IntegrationTestWidgetsFlutterBinding.ensureInitialized();
  binding.framePolicy = LiveTestWidgetsFlutterBindingFramePolicy.fullyLive;

  testWidgets('prototype flow: surah list, pages 1, 2, 50, 604, verse and word', (tester) async {
    Perf.start();
    await tester.pumpWidget(const StudyApp());
    await pumpUntil(tester, find.byKey(const ValueKey('surah_1')));
    await settle(tester);

    await binding.watchPerformance(() async {
      final list = find.byKey(const ValueKey('surah_list'));
      await tester.fling(list, const Offset(0, -2000), 4000);
      await settle(tester);
      await tester.fling(list, const Offset(0, 2000), 4000);
      await settle(tester);
    }, reportKey: 'surah_list_scroll');

    // Pages 1 and 2: open al-Fatiha, turn to page 2 and on to 4, then back.
    await tester.tap(find.byKey(const ValueKey('surah_1')));
    await pumpUntil(tester, find.byKey(const ValueKey('w_1:1:1')));
    await settle(tester);
    await binding.watchPerformance(() async {
      await turn(tester, 3);
      await turn(tester, -2);
    }, reportKey: 'page_turns_1_to_4');

    // Tap a verse on page 2, then a word, and close both.
    await binding.watchPerformance(() async {
      await tester.tap(find.byKey(const ValueKey('w_2:2:2')));
      await pumpUntil(tester, find.byKey(const ValueKey('vw_2:2:2')));
      await settle(tester);
      await tester.tap(find.byKey(const ValueKey('vw_2:2:2')));
      await pumpUntil(tester, find.byKey(const ValueKey('word')));
      await settle(tester);
      await closeTop(tester);
      await closeTop(tester);
    }, reportKey: 'verse_and_word_page_2');
    await closeTop(tester); // back to the surah list

    // Page 50 (start of Al Imran) and page 604 via the search box.
    await openPageBySearch(tester, 'p 50', '3:1:1');
    await binding.watchPerformance(() async {
      await turn(tester, 2);
      await turn(tester, -2);
      await tester.tap(find.byKey(const ValueKey('w_3:1:1')));
      await pumpUntil(tester, find.byKey(const ValueKey('vw_3:1:1')));
      await settle(tester);
      await closeTop(tester);
    }, reportKey: 'page_50');
    await closeTop(tester);

    await openPageBySearch(tester, 'ص ٦٠٤', '112:1:1');
    await binding.watchPerformance(() async {
      await turn(tester, -2);
      await turn(tester, 2);
      await tester.tap(find.byKey(const ValueKey('w_114:1:1')));
      await pumpUntil(tester, find.byKey(const ValueKey('vw_114:1:1')));
      await settle(tester);
      await tester.tap(find.byKey(const ValueKey('vw_114:1:2')));
      await pumpUntil(tester, find.byKey(const ValueKey('word')));
      await settle(tester);
      await closeTop(tester);
      await closeTop(tester);
    }, reportKey: 'page_604');
  });
}
