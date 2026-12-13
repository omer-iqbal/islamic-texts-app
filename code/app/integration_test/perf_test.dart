// Prototype pass criteria (plan 3.2), run on a phone in profile mode:
//
//   flutter drive --profile --driver=test_driver/perf_driver.dart \
//       --target=integration_test/perf_test.dart --dart-define=PERF_TIMELINE=true
//
// Frame timings per step go to build/perf.json; the app's own PERF lines
// (surah list since main, verse_open, word_open) are printed in the console.
//
// The quality gate runs the same flow with `flutter test integration_test -d <phone>`
// (check.ps1 -Phone), without PERF_TIMELINE: recording a timeline makes the app connect
// to its own VM service, which `flutter test` on a phone does not let it reach ("Failed
// to connect to VM Service ... Connection refused"), so the steps run without timings.
import 'package:flutter/rendering.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:integration_test/integration_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:mushaf_study/src/app.dart';
import 'package:mushaf_study/src/mushaf.dart';
import 'package:mushaf_study/src/mushaf_choice/edition.dart';
import 'package:mushaf_study/src/perf.dart';
import 'package:mushaf_study/src/settings.dart';
import 'package:shared_preferences/shared_preferences.dart';

Future<void> pumpUntil(WidgetTester tester, Finder finder, {Duration timeout = const Duration(seconds: 30)}) async {
  final end = DateTime.now().add(timeout);
  while (finder.evaluate().isEmpty) {
    if (DateTime.now().isAfter(end)) throw TestFailure('Timed out waiting for $finder');
    await tester.pump(const Duration(milliseconds: 50));
  }
}

/// Screen centre of word [key] on the page in view, or null if not drawn.
/// Page words are spans in one paragraph per line, not widgets.
Offset? wordCenter(WidgetTester tester, String key) {
  final screen = tester.view.physicalSize / tester.view.devicePixelRatio;
  for (final e in find.byType(RichText).evaluate()) {
    final rich = e.widget as RichText;
    var offset = 0;
    Offset? found;
    rich.text.visitChildren((span) {
      if (span is! TextSpan) {
        offset += 1; // a placeholder
        return true;
      }
      final len = span.text?.length ?? 0;
      if (span is WordSpan && span.wordKey == key) {
        final rp = e.renderObject! as RenderParagraph;
        final boxes = rp.getBoxesForSelection(TextSelection(baseOffset: offset, extentOffset: offset + len));
        if (boxes.isNotEmpty) found = rp.localToGlobal(boxes.first.toRect().center);
        return false;
      }
      offset += len;
      return true;
    });
    if (found != null && (Offset.zero & screen).contains(found!)) return found;
  }
  return null;
}

Future<void> pumpUntilWord(WidgetTester tester, String key) async {
  final end = DateTime.now().add(const Duration(seconds: 30));
  while (wordCenter(tester, key) == null) {
    if (DateTime.now().isAfter(end)) throw TestFailure('Timed out waiting for word $key');
    await tester.pump(const Duration(milliseconds: 50));
  }
}

Future<void> tapWord(WidgetTester tester, String key) async {
  await pumpUntilWord(tester, key);
  await tester.tapAt(wordCenter(tester, key)!);
}

Future<void> settle(WidgetTester tester) async {
  // pumpAndSettle with real time, so database futures can complete.
  for (var i = 0; i < 20; i++) {
    await tester.pump(const Duration(milliseconds: 50));
  }
  await tester.pumpAndSettle();
}

int currentPage() {
  final pages = find.byWidgetPredicate(
    (w) => w.key is ValueKey<String> && ((w.key! as ValueKey<String>).value).startsWith('page_'),
  );
  final keys = pages.evaluate().map((e) => int.parse((e.widget.key! as ValueKey<String>).value.substring(5))).toList();
  if (keys.length != 1) throw TestFailure('expected one page on screen, found $keys');
  return keys.single;
}

/// Turns [n] pages forward (positive) or back (negative) with the page
/// view's own animation, the same frames a swipe produces once the finger
/// lifts. (Synthetic drags from the test do not move the PageView on a live
/// device; real swipes were checked by hand with adb.)
Future<void> turn(WidgetTester tester, int n) async {
  final controller = tester.widget<PageView>(find.byKey(const ValueKey('pages'))).controller!;
  for (var i = 0; i < n.abs(); i++) {
    final want = currentPage() + n.sign;
    final move = n > 0
        ? controller.nextPage(duration: const Duration(milliseconds: 300), curve: Curves.easeOut)
        : controller.previousPage(duration: const Duration(milliseconds: 300), curve: Curves.easeOut);
    await settle(tester);
    await move;
    await settle(tester);
    if (currentPage() != want) throw TestFailure('turned to page ${currentPage()}, expected $want');
  }
}

/// Opens a surah's first page from the list (typing into the search box
/// does not reach the app under flutter drive on a device; the search
/// parser has its own unit tests).
Future<void> openSurah(WidgetTester tester, int surah, String firstWordKey) async {
  final tile = find.byKey(ValueKey('surah_$surah'));
  await tester.scrollUntilVisible(
    tile,
    600,
    scrollable: find.descendant(of: find.byKey(const ValueKey('surah_list')), matching: find.byType(Scrollable)),
  );
  await settle(tester);
  await tester.tap(tile);
  await pumpUntilWord(tester, firstWordKey);
  await settle(tester);
}

Future<void> closeTop(WidgetTester tester) async {
  await tester.tap(find.byKey(const ValueKey('close')).last);
  await settle(tester);
}

/// Frame timings are recorded only under the perf command above (see the header).
const recordTimeline = bool.fromEnvironment('PERF_TIMELINE');

/// Runs [action], recording its frame timings under [reportKey] when [recordTimeline].
Future<void> measure(IntegrationTestWidgetsFlutterBinding binding, String reportKey, Future<void> Function() action) =>
    recordTimeline ? binding.watchPerformance(action, reportKey: reportKey) : action();

/// Shows [edition]'s pages for this test, in the page view (a surah opens
/// the mushaf, not the Contextual view), and puts back the reader's own
/// choices afterwards (phone checks keep the app's data).
Future<Settings> useMushaf(MushafEdition edition) async {
  final prefs = await SharedPreferences.getInstance();
  for (final key in ['mushaf', 'reading_view']) {
    final before = prefs.getString(key);
    addTearDown(() => before == null ? prefs.remove(key) : prefs.setString(key, before));
  }
  return (await Settings.load())
    ..mushaf = edition
    ..readingView = ReadingView.page;
}

void main() {
  final binding = IntegrationTestWidgetsFlutterBinding.ensureInitialized();
  binding.framePolicy = LiveTestWidgetsFlutterBindingFramePolicy.fullyLive;

  testWidgets('prototype flow: surah list, pages 1, 2, 50, 604, verse and word', (tester) async {
    Perf.start();
    await tester.pumpWidget(StudyApp(settings: await useMushaf(MushafEdition.madinah)));
    await pumpUntil(tester, find.byKey(const ValueKey('home_quran')));
    await settle(tester);
    await tester.tap(find.byKey(const ValueKey('home_quran')));
    await pumpUntil(tester, find.byKey(const ValueKey('surah_1')));
    await settle(tester);

    await measure(binding, 'surah_list_scroll', () async {
      final list = find.byKey(const ValueKey('surah_list'));
      await tester.fling(list, const Offset(0, -2000), 4000);
      await settle(tester);
      await tester.fling(list, const Offset(0, 2000), 4000);
      await settle(tester);
    });

    // Pages 1 and 2: open al-Fatiha, turn to page 2 and on to 4, then back.
    await tester.tap(find.byKey(const ValueKey('surah_1')));
    await pumpUntilWord(tester, '1:1:1');
    await settle(tester);
    await measure(binding, 'page_turns_1_to_4', () async {
      await turn(tester, 3);
      await turn(tester, -2);
    });

    // Tap a verse on page 2, then a word, and close both.
    await measure(binding, 'verse_and_word_page_2', () async {
      await tapWord(tester, '2:2:2');
      await pumpUntil(tester, find.byKey(const ValueKey('vw_2:2:2')));
      await settle(tester);
      await tester.tap(find.byKey(const ValueKey('vw_2:2:2')));
      await pumpUntil(tester, find.byKey(const ValueKey('word')));
      await settle(tester);
      await closeTop(tester);
      await closeTop(tester);
    });
    await closeTop(tester); // back to the surah list

    // Page 50 (start of Al Imran) and page 604 (al-Ikhlas to an-Nas).
    await openSurah(tester, 3, '3:1:1'); // page 50
    await measure(binding, 'page_50', () async {
      await turn(tester, 2);
      await turn(tester, -2);
      await tapWord(tester, '3:1:1');
      await pumpUntil(tester, find.byKey(const ValueKey('vw_3:1:1')));
      await settle(tester);
      await closeTop(tester);
    });
    await closeTop(tester);

    await openSurah(tester, 112, '112:1:1'); // page 604
    await measure(binding, 'page_604', () async {
      await turn(tester, -2);
      await turn(tester, 2);
      await tapWord(tester, '114:1:1');
      await pumpUntil(tester, find.byKey(const ValueKey('vw_114:1:1')));
      await settle(tester);
      await tester.tap(find.byKey(const ValueKey('vw_114:1:2')));
      await pumpUntil(tester, find.byKey(const ValueKey('word')));
      await settle(tester);
      await closeTop(tester);
      await closeTop(tester);
    });
  });

  testWidgets('IndoPak mushaf: pages 1 to 3, a verse, and page 610', (tester) async {
    await tester.pumpWidget(StudyApp(settings: await useMushaf(MushafEdition.indopak)));
    await pumpUntil(tester, find.byKey(const ValueKey('home_quran')));
    await settle(tester);
    await tester.tap(find.byKey(const ValueKey('home_quran')));
    await pumpUntil(tester, find.byKey(const ValueKey('surah_1')));
    await settle(tester);

    await tester.tap(find.byKey(const ValueKey('surah_1')));
    await pumpUntilWord(tester, '1:1:1');
    await settle(tester);
    expect(currentPage(), 1);
    await turn(tester, 2);
    await turn(tester, -1); // page 2: al-Baqara's header, basmala and first ayahs
    await tapWord(tester, '2:2:2');
    await pumpUntil(tester, find.byKey(const ValueKey('vw_2:2:2')));
    await settle(tester);
    await closeTop(tester);
    await closeTop(tester);

    await openSurah(tester, 113, '113:1:1'); // page 610, the last
    expect(currentPage(), 610);
    await tapWord(tester, '114:1:1');
    await pumpUntil(tester, find.byKey(const ValueKey('vw_114:1:1')));
    await settle(tester);
    await closeTop(tester);
    await closeTop(tester);
  });
}
