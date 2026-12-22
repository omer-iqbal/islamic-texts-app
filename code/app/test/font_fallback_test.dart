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
}
