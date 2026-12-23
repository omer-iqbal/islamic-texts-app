import 'package:flutter/rendering.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:mushaf_study/src/hadith.dart';
import 'package:mushaf_study/src/settings.dart';

/// Hafs has no honorific ligatures (U+FD40-FD4F, FDFE, FDFF): they showed as empty boxes. The
/// theme names a bundled backup font, and every Arabic text style inherits it.
void main() {
  test('the backup font is bundled', () async {
    final data = await rootBundle.load('fonts/NotoNaskhArabic-Regular.ttf');
    expect(data.lengthInBytes, greaterThan(100000));
  });

  testWidgets('a Hafs text falls back to the bundled font', (tester) async {
    await tester.pumpWidget(
      MaterialApp(
        theme: themeFor(Palette.light, Brightness.light),
        home: const Scaffold(
          body: Text('\uFD41', style: TextStyle(fontFamily: 'Hafs')),
        ),
      ),
    );
    final p = tester.renderObject<RenderParagraph>(find.text('\uFD41'));
    expect(p.text.style?.fontFamily, 'Hafs');
    expect(p.text.style?.fontFamilyFallback, [arabicFallback]);
  });

  testWidgets('a span in the Hafs font keeps the backup font (U+FD41 drew nothing on the phone)', (tester) async {
    final span = hafsSpan('\u0639\u0645\u0631 \uFD41\u060C', const TextStyle(fontSize: 20));
    final children = span.children!.cast<TextSpan>();
    expect(children.first.style?.fontFamily, 'Hafs');
    // the engine takes a span's font list as given: Hafs alone would lose the fallback
    for (final c in children) {
      if (c.style?.fontFamily != null) expect(c.style?.fontFamilyFallback, [arabicFallback]);
    }
  });

  test('both themes carry the backup font', () {
    for (final b in Brightness.values) {
      expect(themeFor(Palette.light, b).textTheme.bodyMedium?.fontFamilyFallback, [arabicFallback]);
    }
  });

  // Roboto, the default, is no font name on Android: the engine skipped it and drew spaces in the
  // backup font (marks at each space in a lit band). integration_test/font_test.dart checks it on the phone.
  test('English text names the system font before the backup font', () {
    for (final b in Brightness.values) {
      final theme = themeFor(Palette.light, b);
      for (final style in [theme.textTheme.bodyMedium, theme.textTheme.titleMedium, theme.textTheme.labelLarge]) {
        expect(style?.fontFamily, latinFamily);
        expect(style?.fontFamilyFallback, [arabicFallback]);
      }
    }
  });

  testWidgets('English text takes the system font; a Hafs text keeps its own', (tester) async {
    await tester.pumpWidget(
      MaterialApp(
        theme: themeFor(Palette.light, Brightness.light),
        home: const Scaffold(
          body: Column(
            children: [
              Text('that book'),
              Text('\u0643\u062A\u0627\u0628', style: TextStyle(fontFamily: 'Hafs')),
            ],
          ),
        ),
      ),
    );
    final english = tester.renderObject<RenderParagraph>(find.text('that book'));
    expect(english.text.style?.fontFamily, latinFamily);
    final arabic = tester.renderObject<RenderParagraph>(find.text('\u0643\u062A\u0627\u0628'));
    expect(arabic.text.style?.fontFamily, 'Hafs');
    expect(arabic.text.style?.fontFamilyFallback, [arabicFallback]);
  });
}
