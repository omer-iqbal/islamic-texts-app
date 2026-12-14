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

  _allahTests();
}

String _cp(List<int> codes) => String.fromCharCodes(codes);

void _allahTests() {
  // Alif, lam, lam, then shadda, dagger alif, Urdu heh: the font draws this as its Allah ligature.
  final ligature = _cp([0x627, 0x644, 0x644, 0x651, 0x670, 0x6C1]);

  test('Allah gets shadda and dagger alif, so the font draws its Allah ligature', () {
    final kay = _cp([0x20, 0x6A9, 0x6D2]);
    expect(urduDisplay(_cp([0x627, 0x644, 0x644, 0x6C1]) + kay), ligature + kay); // Urdu heh
    expect(urduDisplay(_cp([0x627, 0x644, 0x644, 0x647]) + kay), ligature + kay); // Arabic heh, as Jalandhry spells it
    expect(
      urduDisplay(_cp([0x627, 0x644, 0x62D, 0x645, 0x62F, 0x644, 0x644, 0x6C1])),
      _cp([
        0x627,
        0x644,
        0x62D,
        0x645,
        0x62F,
        0x644,
        0x644,
        0x651,
        0x670,
        0x6C1,
      ]), // Alhamdulillah: no alif before lam-lam
    );
  });

  test('Allah already marked, and other words, are left alone', () {
    expect(urduDisplay(ligature), ligature);
    final other = _cp([0x6A9, 0x6D2, 0x20, 0x646, 0x627, 0x645, 0x20, 0x644, 0x6C1]);
    expect(urduDisplay(other), other);
  });

  testWidgets('UrduText draws Allah with the marks', (tester) async {
    final s = await Settings.load();
    final plain = _cp([0x627, 0x644, 0x644, 0x6C1]);
    await tester.pumpWidget(
      MaterialApp(
        home: SettingsScope(
          settings: s,
          child: Scaffold(body: UrduText(plain)),
        ),
      ),
    );
    expect(tester.widget<Text>(find.byType(Text)).data, ligature);
  });
}
