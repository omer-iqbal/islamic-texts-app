import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:mushaf_study/src/pinch.dart';
import 'package:mushaf_study/src/settings.dart';
import 'package:shared_preferences/shared_preferences.dart';

/// ui-list.md: pinching out makes the text bigger and in smaller, on the text screens; one finger still
/// scrolls and swipes, and a pinch does neither.
void main() {
  late Settings settings;

  setUp(() async {
    SharedPreferences.setMockInitialValues({});
    settings = await Settings.load();
  });

  test('both sizes by the same ratio, each within its own limits, to half a point', () {
    expect(pinchSizes(30, 16, 1.5), (45.0, 24.0));
    expect(pinchSizes(30, 16, 2), (48.0, 26.0), reason: 'the maximums');
    expect(pinchSizes(30, 16, 0.1), (20.0, 12.0), reason: 'the minimums');
    expect(pinchSizes(30, 16, 1.01), (30.5, 16.0));
  });

  /// Two pages of a PageView, each a scrolling list, as the Verse and Hadith screens.
  Future<PageController> pump(WidgetTester tester) async {
    final pages = PageController();
    await tester.pumpWidget(
      SettingsScope(
        settings: settings,
        child: MaterialApp(
          home: PinchTextSize(
            child: Scaffold(
              body: PageView(
                controller: pages,
                children: [
                  for (final p in ['A', 'B'])
                    ListView(
                      key: ValueKey('list_$p'),
                      children: [for (var i = 0; i < 60; i++) SizedBox(height: 40, child: Text('$p$i'))],
                    ),
                ],
              ),
            ),
          ),
        ),
      ),
    );
    return pages;
  }

  Future<void> pinch(WidgetTester tester, double from, double to) async {
    const c = Offset(400, 300);
    final a = await tester.startGesture(c - Offset(from, 0));
    final b = await tester.startGesture(c + Offset(from, 0));
    for (var i = 1; i <= 10; i++) {
      final d = from + (to - from) * i / 10;
      await a.moveTo(c - Offset(d, 0));
      await b.moveTo(c + Offset(d, 0));
      await tester.pump();
    }
    await a.up();
    await b.up();
    await tester.pumpAndSettle();
  }

  testWidgets('pinching out makes both sizes bigger, in smaller; the page and the list stay', (tester) async {
    final pages = await pump(tester);
    await pinch(tester, 50, 75);
    expect(settings.arabicSize, 45);
    expect(settings.englishSize, 24);
    expect(pages.page, 0, reason: 'the pinch did not turn the page');
    expect(tester.getTopLeft(find.text('A0')).dy, 0, reason: 'nor scroll the list');
    await pinch(tester, 80, 40);
    expect(settings.arabicSize, 22.5);
    expect(settings.englishSize, 12);
    expect((await Settings.load()).arabicSize, 22.5, reason: 'kept for next time');
  });

  testWidgets('one finger still scrolls and swipes', (tester) async {
    final pages = await pump(tester);
    await tester.drag(find.byKey(const ValueKey('list_A')), const Offset(0, -200));
    await tester.pumpAndSettle();
    expect(tester.getTopLeft(find.text('A10')).dy, lessThan(300), reason: 'A10 was at 400');
    await tester.fling(find.byKey(const ValueKey('list_A')), const Offset(-400, 0), 1000);
    await tester.pumpAndSettle();
    expect(pages.page, 1);
    expect(settings.arabicSize, Settings.arabicDefault, reason: 'one finger changes no size');
  });
}
