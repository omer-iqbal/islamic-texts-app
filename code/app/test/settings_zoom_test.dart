import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:mushaf_study/src/settings.dart';
import 'package:mushaf_study/src/zoom.dart';
import 'package:shared_preferences/shared_preferences.dart';

void main() {
  group('settings', () {
    setUp(() => SharedPreferences.setMockInitialValues({}));

    test('defaults, then values are kept', () async {
      final s = await Settings.load();
      expect(s.theme, ThemeChoice.system);
      expect(s.arabicSize, Settings.arabicDefault);
      expect(s.englishScale, 1.0);
      s.theme = ThemeChoice.blue;
      s.arabicSize = 40;
      s.englishSize = 20;
      final again = await Settings.load();
      expect(again.theme, ThemeChoice.blue);
      expect((again.theme.mode, again.theme.darkPalette), (ThemeMode.dark, Palette.blue));
      expect(again.arabicSize, 40);
      expect(again.englishScale, 20 / Settings.englishDefault);
    });

    testWidgets('sliders change the sizes', (tester) async {
      final s = await Settings.load();
      await tester.pumpWidget(
        MaterialApp(
          theme: themeFor(Palette.light, Brightness.light),
          home: SettingsScope(
            settings: s,
            child: const Scaffold(body: TextSizeControls()),
          ),
        ),
      );
      await tester.drag(find.byKey(const ValueKey('arabic_size')), const Offset(400, 0));
      await tester.pump();
      expect(s.arabicSize, Settings.arabicMax);
      await tester.drag(find.byKey(const ValueKey('english_size')), const Offset(-400, 0));
      await tester.pump();
      expect(s.englishSize, Settings.englishMin);
    });
  });

  group('zoomable page', () {
    late PageController pager;
    var zoomed = false;

    Future<void> pumpPager(WidgetTester tester) async {
      pager = PageController();
      zoomed = false;
      await tester.pumpWidget(
        MaterialApp(
          home: StatefulBuilder(
            builder: (context, setState) => PageView.builder(
              controller: pager,
              physics: zoomed ? const NeverScrollableScrollPhysics() : null,
              itemCount: 3,
              itemBuilder: (context, i) => ZoomablePage(
                onZoomed: (z) => setState(() => zoomed = z),
                child: ColoredBox(
                  color: Colors.white,
                  child: Center(child: Text('page $i')),
                ),
              ),
            ),
          ),
        ),
      );
    }

    Future<void> pinch(WidgetTester tester, double apart) async {
      final c = tester.getCenter(find.byType(PageView));
      final a = await tester.startGesture(c - const Offset(20, 0));
      final b = await tester.startGesture(c + const Offset(20, 0));
      for (var i = 1; i <= 10; i++) {
        await a.moveTo(c - Offset(20 + apart * i / 10, 0));
        await b.moveTo(c + Offset(20 + apart * i / 10, 0));
        await tester.pump();
      }
      await a.up();
      await b.up();
      await tester.pumpAndSettle();
    }

    testWidgets('a swipe turns the page at normal size', (tester) async {
      await pumpPager(tester);
      await tester.fling(find.byType(PageView), const Offset(-300, 0), 1000);
      await tester.pumpAndSettle();
      expect(pager.page, 1);
    });

    testWidgets('pinch zooms in and stops page turns; reset returns', (tester) async {
      await pumpPager(tester);
      await pinch(tester, 100);
      expect(zoomed, isTrue);
      await tester.fling(find.byType(PageView), const Offset(-300, 0), 1000);
      await tester.pumpAndSettle();
      expect(pager.page, 0); // the swipe moved the zoomed page, not to the next
      await tester.tap(find.byKey(const ValueKey('zoom_reset')));
      await tester.pumpAndSettle();
      expect(zoomed, isFalse);
      await tester.fling(find.byType(PageView), const Offset(-300, 0), 1000);
      await tester.pumpAndSettle();
      expect(pager.page, 1);
    });
  });
}
