// English text on the phone, with the phone's own fonts. Run by check.ps1 -Phone.
//
// The theme's default font, Roboto, is not a font name on Android, so the engine skipped it and
// began at the Arabic backup font: spaces came from Noto Naskh and letters from the system font,
// and a lit word band had marks at each space. The letters and the spaces must now come from one
// font, so they stand in boxes of one height.
import 'package:flutter_test/flutter_test.dart';
import 'package:integration_test/integration_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:mushaf_study/src/settings.dart';

/// The text's boxes from [a] to [b], laid out in [style].
List<TextBox> _boxes(String text, TextStyle style, int a, int b) {
  final painter = TextPainter(
    text: TextSpan(text: text, style: style),
    textDirection: TextDirection.ltr,
  )..layout();
  final boxes = painter.getBoxesForSelection(TextSelection(baseOffset: a, extentOffset: b));
  painter.dispose();
  return boxes;
}

TextStyle _english(double? height) =>
    themeFor(Palette.light, Brightness.light).textTheme.bodyMedium!.merge(TextStyle(fontSize: 16, height: height));

void main() {
  IntegrationTestWidgetsFlutterBinding.ensureInitialized();

  testWidgets('a space in English text stands in a box as high as its letters', (tester) async {
    for (final height in [null, 1.5, 1.9]) {
      final style = _english(height);
      const text = 'that book, (here)';
      final letters = _boxes(text, style, 0, 4).single;
      for (final (a, what) in [(4, 'space'), (9, 'comma'), (11, 'bracket')]) {
        final box = _boxes(text, style, a, a + 1).single;
        expect(box.top, moreOrLessEquals(letters.top, epsilon: 0.5), reason: '$what top, height $height');
        expect(box.bottom, moreOrLessEquals(letters.bottom, epsilon: 0.5), reason: '$what bottom, height $height');
      }
    }
  });

  testWidgets('Arabic and an honorific in English text are still drawn', (tester) async {
    final style = _english(1.5);
    for (final word in ['\u0643\u062A\u0627\u0628', '\uFD41', '\uFDFA']) {
      final text = 'a $word b';
      final box = _boxes(text, style, 2, 2 + word.length);
      expect(box, isNotEmpty, reason: word.codeUnits.toString());
      final width = box.map((b) => b.right - b.left).reduce((x, y) => x + y);
      expect(width, greaterThan(4), reason: 'drawn, not a gap: ${word.codeUnits}');
    }
  });
}
