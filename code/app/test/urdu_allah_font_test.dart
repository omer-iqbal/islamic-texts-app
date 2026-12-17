import 'dart:io';
import 'dart:ui' as ui;

import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

/// The pixels of [text] drawn in [family].
Future<Uint8List> draw(String text, String family) async {
  final tp = TextPainter(
    text: TextSpan(
      text: text,
      style: TextStyle(fontFamily: family, fontSize: 40, color: const Color(0xFF000000)),
    ),
    textDirection: TextDirection.rtl,
  )..layout();
  final rec = ui.PictureRecorder();
  tp.paint(Canvas(rec), Offset.zero);
  final img = await rec.endRecording().toImage(tp.width.ceil() + 1, tp.height.ceil() + 1);
  final bytes = await img.toByteData(format: ui.ImageByteFormat.rawRgba);
  return bytes!.buffer.asUint8List();
}

/// What the app did before the font had the rule (lib/src/urdu.dart, until 2026-12-18): lam, lam,
/// heh got shadda and dagger alif, and Urdu heh, so that the original font drew its ligature.
String urduDisplay(String text) =>
    text.replaceAll(RegExp('\u0644\u0644[\u0647\u06C1]'), '\u0644\u0644\u0651\u0670\u06C1');

void main() {
  setUpAll(() async {
    for (final (family, file) in [('Plain', 'NotoNastaliqUrdu.ttf'), ('Allah', 'NotoNastaliqUrdu-Allah.ttf')]) {
      final loader = FontLoader(family)
        ..addFont(Future.value(ByteData.sublistView(File('fonts/$file').readAsBytesSync())));
      await loader.load();
    }
  });

  // Words: Allah (alif lam lam heh), lillah (lam lam heh), the Arabic heh, and a word with no Allah.
  const words = [
    '\u0627\u0644\u0644\u06C1',
    '\u0627\u0644\u0644\u0647',
    '\u0628\u0633\u0645 \u0627\u0644\u0644\u06C1 \u0627\u0644\u0631\u062D\u0645\u0646',
    '\u0627\u0644\u062D\u0645\u062F \u0644\u0644\u06C1',
    '\u06A9\u062A\u0627\u0628',
  ];

  testWidgets('the bundled copy draws the stored letters as the original drew them with the marks added', (
    tester,
  ) async {
    await tester.runAsync(() async {
      for (final w in words) {
        final withRule = await draw(w, 'Allah');
        final displayed = await draw(urduDisplay(w), 'Plain');
        expect(withRule, displayed, reason: 'word ${words.indexOf(w)}');
      }
      // And the rule is needed: without it the plain letters are drawn differently.
      expect(await draw(words.first, 'Plain'), isNot(await draw(urduDisplay(words.first), 'Plain')));
      // Text that already has the marks is drawn as before (the rule does not add them twice).
      final marked = urduDisplay(words.first);
      expect(await draw(marked, 'Allah'), await draw(marked, 'Plain'));
    });
  });
}
