import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:mushaf_study/src/settings.dart';
import 'package:mushaf_study/src/urdu.dart';
import 'package:shared_preferences/shared_preferences.dart';

// Written as escapes: source files hold no Arabic script.
const _sample = 'شروع اللہ کے نام سے';

Future<void> _pump(WidgetTester tester, Settings s) => tester.pumpWidget(
  MaterialApp(
    theme: themeFor(Palette.light, Brightness.light),
    home: SettingsScope(
      settings: s,
      child: const Scaffold(body: UrduText(_sample)),
    ),
  ),
);

void main() {
  setUp(() => SharedPreferences.setMockInitialValues({}));

  testWidgets('Urdu text is Noto Nastaliq Urdu, right to left, with the tall Nastaliq line height', (tester) async {
    await _pump(tester, await Settings.load());
    final text = tester.widget<Text>(find.byType(Text));
    expect(text.style!.fontFamily, nastaliqFamily);
    expect(text.textDirection, TextDirection.rtl);
    expect(text.style!.height, nastaliqHeight);
  });

  testWidgets('the size slider scales Urdu text', (tester) async {
    final s = await Settings.load();
    await _pump(tester, s);
    final base = tester.widget<Text>(find.byType(Text)).style!.fontSize!;
    s.englishSize = Settings.englishMax;
    await tester.pump();
    expect(tester.widget<Text>(find.byType(Text)).style!.fontSize!, greaterThan(base));
  });
}
