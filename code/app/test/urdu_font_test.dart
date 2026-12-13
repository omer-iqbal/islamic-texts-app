import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:mushaf_study/src/settings.dart';
import 'package:mushaf_study/src/urdu.dart';
import 'package:shared_preferences/shared_preferences.dart';

Future<void> _pump(WidgetTester tester, Settings s, Widget body) => tester.pumpWidget(
  MaterialApp(
    theme: themeFor(Palette.light, Brightness.light),
    home: SettingsScope(
      settings: s,
      child: Scaffold(body: body),
    ),
  ),
);

void main() {
  setUp(() => SharedPreferences.setMockInitialValues({}));

  test('the chosen Urdu font is kept; Noto Nastaliq is the default', () async {
    final s = await Settings.load();
    expect(s.urduFont, UrduFont.nastaliq);
    s.urduFont = UrduFont.system;
    expect((await Settings.load()).urduFont, UrduFont.system);
  });

  testWidgets('Urdu text gets the chosen font, right to left, and Nastaliq gets more line height', (tester) async {
    final s = await Settings.load();
    await _pump(tester, s, const UrduText(urduSample));

    var text = tester.widget<Text>(find.byType(Text));
    expect(text.style!.fontFamily, nastaliqFamily);
    expect(text.textDirection, TextDirection.rtl);
    final nastaliqHeightUsed = text.style!.height!;
    expect(nastaliqHeightUsed, nastaliqHeight);

    s.urduFont = UrduFont.system;
    await tester.pump();
    text = tester.widget<Text>(find.byType(Text));
    expect(text.style!.fontFamily, isNull);
    expect(text.textDirection, TextDirection.rtl);
    expect(text.style!.height!, lessThan(nastaliqHeightUsed));
  });

  testWidgets('the size slider scales Urdu text', (tester) async {
    final s = await Settings.load();
    await _pump(tester, s, const UrduText(urduSample));
    final base = tester.widget<Text>(find.byType(Text)).style!.fontSize!;
    s.englishSize = Settings.englishMax;
    await tester.pump();
    expect(tester.widget<Text>(find.byType(Text)).style!.fontSize!, greaterThan(base));
  });

  testWidgets('the Settings control switches the font of the preview', (tester) async {
    final s = await Settings.load();
    await _pump(tester, s, const UrduFontControl());
    expect(tester.widget<Text>(find.byKey(const ValueKey('urdu_preview'))).style!.fontFamily, nastaliqFamily);

    await tester.tap(find.text('Current font'));
    await tester.pump();
    expect(s.urduFont, UrduFont.system);
    expect(tester.widget<Text>(find.byKey(const ValueKey('urdu_preview'))).style!.fontFamily, isNull);

    await tester.tap(find.text('Noto Nastaliq'));
    await tester.pump();
    expect(s.urduFont, UrduFont.nastaliq);
  });

  testWidgets('the Settings screen offers the Urdu font option', (tester) async {
    final s = await Settings.load();
    await tester.pumpWidget(
      MaterialApp(
        theme: themeFor(Palette.light, Brightness.light),
        home: SettingsScope(settings: s, child: const SettingsScreen()),
      ),
    );
    await tester.scrollUntilVisible(find.byKey(const ValueKey('urdu_font')), 300);
    expect(find.text('Urdu font'), findsOneWidget);
  });
}
