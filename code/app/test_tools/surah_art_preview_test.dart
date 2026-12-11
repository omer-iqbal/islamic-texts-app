// Draws the surah list rows and Mushaf header bands to PNG (light and dark).
//   flutter test test_tools/surah_art_preview_test.dart
import 'dart:io';
import 'dart:ui' as ui;

import 'package:flutter/rendering.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:mushaf_study/src/settings.dart';
import 'package:mushaf_study/src/surah_art.dart';

Future<void> load(String family, String file) async {
  final bytes = File('assets/fonts/$file').readAsBytesSync();
  await (FontLoader(family)..addFont(Future.value(ByteData.view(bytes.buffer)))).load();
}

Widget panel(Palette p, Brightness b) => Theme(
  data: themeFor(p, b),
  child: Builder(
    builder: (context) => ColoredBox(
      color: p.paper,
      child: Directionality(
        textDirection: TextDirection.rtl,
        child: Column(
          children: [
            for (final n in [1, 2, 18, 36, 112, 114])
              SizedBox(
                height: 84,
                child: Material(
                  type: MaterialType.transparency,
                  child: Row(
                    children: [
                      const SizedBox(width: 14),
                      SurahNumber(n),
                      const SizedBox(width: 14),
                      SurahName(n, '', size: 40),
                      const SizedBox(width: 12),
                      const Expanded(
                        child: Text(
                          'Al-Fatiha\nThe Opening\n7 ayahs',
                          textDirection: TextDirection.ltr,
                          maxLines: 3,
                          style: TextStyle(fontSize: 12),
                        ),
                      ),
                    ],
                  ),
                ),
              ),
            for (final n in [1, 2, 9, 112])
              Material(
                type: MaterialType.transparency,
                child: Padding(
                  padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 6),
                  child: SizedBox(height: 44, child: SurahHeaderBand(n, '')),
                ),
              ),
          ],
        ),
      ),
    ),
  ),
);

void main() {
  testWidgets('surah art', (tester) async {
    await tester.runAsync(() async {
      await load('SurahName', 'surah_name.ttf');
      await load('SurahHeader', 'surah_header.ttf');
    });
    final key = GlobalKey();
    tester.view.physicalSize = const Size(840, 760);
    tester.view.devicePixelRatio = 1;
    await tester.pumpWidget(
      MaterialApp(
        debugShowCheckedModeBanner: false,
        home: RepaintBoundary(
          key: key,
          child: Row(
            crossAxisAlignment: CrossAxisAlignment.start,
            children: [
              Expanded(child: panel(Palette.light, Brightness.light)),
              Expanded(child: panel(Palette.dark, Brightness.dark)),
            ],
          ),
        ),
      ),
    );
    await tester.pumpAndSettle();
    await tester.runAsync(() async {
      final image = await (key.currentContext!.findRenderObject()! as RenderRepaintBoundary).toImage();
      final png = await image.toByteData(format: ui.ImageByteFormat.png);
      File('../../output/reports/fonts_preview/surah_art.png').writeAsBytesSync(png!.buffer.asUint8List());
    });
  });
}
