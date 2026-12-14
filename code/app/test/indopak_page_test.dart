import 'dart:io';

import 'package:flutter/rendering.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:mushaf_study/src/content.dart';
import 'package:mushaf_study/src/mushaf.dart';
import 'package:mushaf_study/src/mushaf_choice/edition.dart';
import 'package:mushaf_study/src/settings.dart';
import 'package:shared_preferences/shared_preferences.dart';
import 'package:sqflite_common_ffi/sqflite_ffi.dart';

// The real content database and IndoPak font, if app_bundle.py has built them.
const _content = 'assets/content.sqlite', _font = 'assets/fonts/indopak.ttf';
final _missing = File(_content).existsSync() && File(_font).existsSync()
    ? null
    : 'run app_bundle.py first: $_content or $_font is missing';

Future<void> _loadFont() async {
  final bytes = File(_font).readAsBytesSync();
  await (FontLoader('IndoPak')..addFont(Future.value(ByteData.sublistView(Uint8List.fromList(bytes))))).load();
}

Future<Database> _open() => databaseFactoryFfiNoIsolate.openDatabase(
  File(_content).absolute.path,
  options: OpenDatabaseOptions(readOnly: true),
);

Future<List<PageData>> _pages(Database db) async => [
  for (var page = 1; page <= MushafEdition.indopak.pageCount; page++) await _page(db, page),
];

Future<PageData> _page(Database db, int page) async {
  final lines = [
    for (final r in await db.rawQuery(
      "SELECT line, line_type, is_centered, surah_no FROM mushaf_line WHERE mushaf_id = 'indopak' AND page = ? "
      'ORDER BY line',
      [page],
    ))
      PageLine(r['line'] as int, r['line_type'] as String, r['is_centered'] == 1, r['surah_no'] as int?),
  ];
  final byLine = {for (final l in lines) l.line: l};
  for (final r in await db.rawQuery(
    'SELECT w.surah_no, w.ayah_no, w.word_position, w.kind, i.text, i.line FROM mushaf_word i '
    "JOIN word w USING (word_id) WHERE i.mushaf_id = 'indopak' AND i.page = ? ORDER BY i.line, i.word_id",
    [page],
  )) {
    final (s, a) = (r['surah_no'] as int, r['ayah_no'] as int);
    byLine[r['line'] as int]!.words.add(
      PageWord('$s:$a:${r['word_position']}', r['text'] as String, s, a, r['kind'] == 'ayah_end'),
    );
  }
  return PageData(page, lines, 1, 1, edition: MushafEdition.indopak);
}

/// A line drawn as the page draws it: words as separate spans with a space between.
double _drawnWidth(PageLine line, double size, double wordSpacing) {
  final spans = <InlineSpan>[];
  for (final w in line.words) {
    if (spans.isNotEmpty) spans.add(const TextSpan(text: ' '));
    spans.add(TextSpan(text: w.glyph));
  }
  final tp = TextPainter(
    text: TextSpan(
      children: spans,
      style: TextStyle(fontFamily: 'IndoPak', fontSize: size, height: 1.0, letterSpacing: 0, wordSpacing: wordSpacing),
    ),
    textDirection: TextDirection.rtl,
    maxLines: 1,
  )..layout();
  final w = tp.width;
  tp.dispose();
  return w;
}

void main() {
  test('real data: every justified IndoPak line fills the page width exactly, its gaps squeezed no further than '
      'a quarter of a space', () async {
    await _loadFont();
    final db = await _open();
    addTearDown(db.close);
    final tp = TextPainter(
      text: const TextSpan(
        text: ' ',
        style: TextStyle(fontFamily: 'IndoPak', fontSize: 100),
      ),
      textDirection: TextDirection.rtl,
    )..layout();
    final spaceEm = tp.width / 100;
    tp.dispose();
    // The Galaxy A16's page (364 x 672 dp).
    for (final (width, lineHeight) in [(364.0, 44.8)]) {
      var lines = 0, squeezed = 0;
      final misfits = <String>[];
      for (final data in await _pages(db)) {
        final layout = PageLayout.of(data, width, lineHeight);
        for (final line in data.lines) {
          final ws = layout.wordSpacing[line.line];
          if (ws == null || line.centered) continue;
          lines++;
          if (ws < 0) squeezed++;
          // Bug found on the phone: counting every space as a gap pushed lines past the page edge, cutting
          // off a word (page 3 line 7).
          final drawn = _drawnWidth(line, layout.fontSize, ws);
          if ((drawn - width).abs() > 0.5 || ws < -(1 - PageLayout.indoPakMinGap) * spaceEm * layout.fontSize - 0.01) {
            misfits.add('page ${data.page} line ${line.line}: ${drawn.toStringAsFixed(1)} dp');
          }
        }
      }
      expect(misfits.take(5), isEmpty, reason: '${misfits.length} lines at width $width');
      expect(lines, greaterThan(8800));
      expect(squeezed, greaterThan(lines ~/ 2), reason: 'most lines are set closer than the font space');
    }
  }, skip: _missing);

  testWidgets('real data: the page keeps every word of a squeezed line on its one line', (tester) async {
    // Found by the user on the phone: page 3 line 7 lost its last word. With word spacing below zero, a line
    // laid out with softWrap off (at infinite width) had its last word moved to a hidden second line.
    late Content content;
    late Settings settings;
    await tester.runAsync(() async {
      await _loadFont();
      final db = await _open();
      addTearDown(db.close);
      final surahs = [
        for (final r in await db.rawQuery('SELECT surah_no, ayah_count FROM surah ORDER BY surah_no'))
          Surah(r['surah_no'] as int, r['ayah_count'] as int, true, 1, '', '', ''),
      ];
      SharedPreferences.setMockInitialValues({});
      settings = await Settings.load();
      content = await Content.forTest(db, await SharedPreferences.getInstance(), surahs);
    });
    tester.view.physicalSize = const Size(384, 720); // the Galaxy A16's page width (364 dp) after padding
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.reset);
    var lines = 0;
    final dropped = <String>[];
    for (var page = 3; page <= MushafEdition.indopak.pageCount; page += 8) {
      await tester.runAsync(() => content.page(page, MushafEdition.indopak));
      await tester.pumpWidget(
        MaterialApp(
          theme: themeFor(Palette.light, Brightness.light),
          home: SettingsScope(
            settings: settings,
            child: Scaffold(
              body: MushafPageView(
                key: ValueKey(page),
                content: content,
                page: page,
                edition: MushafEdition.indopak,
                selected: ValueNotifier(null),
                onTap: (_) {},
              ),
            ),
          ),
        ),
      );
      await tester.runAsync(() => Future<void>.delayed(const Duration(milliseconds: 20)));
      await tester.pump();
      for (final e in find.byType(RichText).evaluate()) {
        final text = (e.widget as RichText).text;
        var words = false;
        text.visitChildren((s) => !(words = s is WordSpan));
        if (!words) continue;
        lines++;
        final paragraph = e.renderObject! as RenderParagraph;
        if (paragraph.didExceedMaxLines) dropped.add('page $page: ${paragraph.size.width.toStringAsFixed(1)} dp');
      }
    }
    expect(lines, greaterThan(1000));
    expect(dropped.take(5), isEmpty, reason: '${dropped.length} lines lost words');
  }, skip: _missing != null);
}
