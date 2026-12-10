// Draws surah-name fonts to PNG with Flutter's own text engine (what the app
// would show). Not part of the test suite: run with
//   flutter test test_tools/font_preview_test.dart
import 'dart:convert';
import 'dart:io';
import 'dart:ui' as ui;

import 'package:flutter/rendering.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';

const fonts = '../../data/raw/fonts';
const out = '../../output/reports/fonts_preview';

Future<void> load(String family, String file) async {
  final bytes = File('$fonts/$file').readAsBytesSync();
  await (FontLoader(family)..addFont(Future.value(ByteData.view(bytes.buffer)))).load();
}

Future<void> shoot(WidgetTester tester, String name, List<(String label, String text)> cells, String family) async {
  final key = GlobalKey();
  tester.view.physicalSize = const Size(1400, 2600);
  tester.view.devicePixelRatio = 1;
  await tester.pumpWidget(
    MaterialApp(
      debugShowCheckedModeBanner: false,
      home: RepaintBoundary(
        key: key,
        child: ColoredBox(
          color: const Color(0xFFFFFBF0),
          child: Wrap(
            children: [
              for (final (label, text) in cells)
                SizedBox(
                  width: 140,
                  height: 92,
                  child: Column(
                    children: [
                      Text(label, style: const TextStyle(fontSize: 11, color: Color(0xFF888888))),
                      Text(
                        text,
                        textDirection: TextDirection.rtl,
                        maxLines: 1,
                        style: TextStyle(fontFamily: family, fontSize: 40, color: const Color(0xFF1C1B17)),
                      ),
                    ],
                  ),
                ),
            ],
          ),
        ),
      ),
    ),
  );
  await tester.pumpAndSettle();
  await tester.runAsync(() async {
    final boundary = key.currentContext!.findRenderObject()! as RenderRepaintBoundary;
    final image = await boundary.toImage();
    final png = await image.toByteData(format: ui.ImageByteFormat.png);
    File('$out/$name.png').writeAsBytesSync(png!.buffer.asUint8List());
  });
}

void main() {
  testWidgets('surah-name-v2', (tester) async {
    await tester.runAsync(() => load('v2', 'surah-name-v2.ttf'));
    await shoot(tester, 'flutter_v2', [
      for (var n = 1; n <= 114; n++) ('$n  surah${'$n'.padLeft(3, '0')}', 'surah${'$n'.padLeft(3, '0')}'),
    ], 'v2');
  });
  testWidgets('kfgqpc surah_names', (tester) async {
    await tester.runAsync(() => load('kf', 'surah_names.ttf'));
    final codes = (jsonDecode(File('$out/kfgqpc_codes.json').readAsStringSync()) as List).cast<int>();
    await shoot(tester, 'flutter_kfgqpc', [
      for (final c in codes) (c.toRadixString(16).toUpperCase(), String.fromCharCode(c)),
    ], 'kf');
  });
  testWidgets('surah-name-v1 and header in Flutter', (tester) async {
    await tester.runAsync(() async {
      await load('v1', 'surah-name-v1.ttf');
    });
    await shoot(tester, 'flutter_v1', [
      for (var n = 1; n <= 114; n++) ('$n', 'surah${'$n'.padLeft(3, '0')}'),
    ], 'v1');
  });
}
