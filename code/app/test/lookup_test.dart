import 'dart:io';

import 'package:flutter/gestures.dart';
import 'package:flutter/rendering.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:mushaf_study/src/content.dart';
import 'package:mushaf_study/src/lookup.dart';
import 'package:mushaf_study/src/settings.dart';
import 'package:mushaf_study/src/shamela_text.dart';
import 'package:path/path.dart' as p;
import 'package:shared_preferences/shared_preferences.dart';
import 'package:sqflite_common_ffi/sqflite_ffi.dart';

import 'edits_own_test.dart' as own;
import 'mushaf_choice_test.dart' as base;
import 'notes_test.dart' as notes;

// Words: kitab (with and without vowels), bi-kitabihi, qala.
const kitab = '\u0643\u0650\u062A\u064E\u0627\u0628\u064D';
const kitabBare = '\u0643\u062A\u0627\u0628';
const wabikitabihi = '\u0648\u064E\u0628\u0650\u0643\u0650\u062A\u064E\u0627\u0628\u0650\u0647\u0650';
const qala = '\u0642\u064E\u0627\u0644\u064E';

/// word_form as code/pipeline/word_forms.py builds it, and two analyses.
Future<void> addWordForms(Database h) async {
  await h.execute('CREATE TABLE IF NOT EXISTS hadith_analysis (id INTEGER PRIMARY KEY, source TEXT, segments TEXT)');
  await h.insert('hadith_analysis', {
    'id': 7,
    'source': 'farahidi',
    'segments': 'STEM\tN\t$kitab\t\u0643\u0650\u062A\u064E\u0627\u0628\tktb\t\u0643 \u062A \u0628\tSTEM|POS:N',
  });
  await h.insert('hadith_analysis', {
    'id': 9,
    'source': 'farahidi',
    'segments': 'STEM\tV\t$qala\t\u0642\u064E\u0627\u0644\u064E\tqwl\t\u0642 \u0648 \u0644\tSTEM|POS:V',
  });
  await h.execute('CREATE TABLE word_form (kind TEXT, form TEXT, analyses TEXT, PRIMARY KEY (kind, form))');
  for (final (kind, form, a) in [
    ('v', kitab, '7*3'),
    ('b', kitabBare, '7*3 8*1'),
    ('s', kitabBare, '7*3 8*1 1*1 2*1 3*1 4*1'),
    ('v', qala, '9*5'),
  ]) {
    await h.insert('word_form', {'kind': kind, 'form': form, 'analyses': a});
  }
}

void main() {
  sqfliteFfiInit();

  group('spellings, the same cases as code/pipeline/tests/test_word_forms.py', () {
    const cases = [
      (
        '\u0643\u0650\u062A\u064E\u0627\u0628\u064C',
        '\u0643\u0650\u062A\u064E\u0627\u0628\u064C',
        '\u0643\u062A\u0627\u0628',
      ),
      (
        '\u0671\u0644\u0640\u0644\u0651\u064E\u0647',
        '\u0627\u0644\u0644\u0651\u064E\u0647',
        '\u0627\u0644\u0644\u0647',
      ),
      ('\u0641\u0650\u0649', '\u0641\u0650\u064A', '\u0641\u064A'),
      ('\u0627\u0654\u0645\u0631', '\u0623\u0645\u0631', '\u0627\u0645\u0631'),
      ('\u0627\u0653\u0645\u064E\u0646\u064E', '\u0622\u0645\u064E\u0646\u064E', '\u0627\u0645\u0646'),
      ('\u0647\u064E\u0670\u0630\u064E\u0627', '\u0647\u064E\u0670\u0630\u064E\u0627', '\u0647\u0630\u0627'),
    ];
    for (final (i, (word, norm, b)) in cases.indexed) {
      test('case $i', () {
        expect(normalized(word), norm);
        expect(bare(word), b);
      });
    }
  });

  test('a word without the punctuation and digits around it', () {
    expect(arabicWord('\u00AB$kitab\u060C'), kitab);
    expect(arabicWord('12 ()'), '');
  });

  test('the stems of wa-bi-kitabihi include kitab', () {
    final stems = stemsOf(bare(wabikitabihi));
    expect(stems, contains(kitabBare));
    expect(stems.first, bare(wabikitabihi));
    expect(stems.toSet().length, stems.length);
  });

  group('lookUp', () {
    late Database h;
    setUp(() async {
      h = await databaseFactoryFfiNoIsolate.openDatabase(inMemoryDatabasePath);
      await addWordForms(h);
    });
    tearDown(() => h.close());

    test('with its vowels first', () async {
      final r = (await lookUp(h, kitab))!;
      expect(r.how, 'v');
      expect(r.analyses, [7]);
    });
    test('then by its letters', () async {
      final r = (await lookUp(h, '\u0643\u062A\u0627\u0628'))!;
      expect(r.how, 'b');
      expect(r.analyses, [7, 8]);
    });
    test('then a stem, after taking off wa-, bi- and -hi; at most maxReadings', () async {
      final r = (await lookUp(h, '$wabikitabihi\u060C'))!;
      expect(r.how, 's');
      expect(r.word, wabikitabihi);
      expect(r.analyses, [7, 8, 1, 2, 3].take(maxReadings));
    });
    test('nothing for an unknown word or a single letter', () async {
      expect(await lookUp(h, '\u0632\u0632\u0632\u0632'), isNull);
      expect(await lookUp(h, '\u0648'), isNull);
    });
  });

  test('a looked-up key gives back its analysis and word', () {
    expect(splitLookupKey(lookupKey(7, kitab)), (7, kitab));
    expect(isLookupWord(lookupKey(7, kitab)), isTrue);
    expect(isHadithWord(lookupKey(7, kitab)), isFalse);
  });

  group('the Word screen reads a looked-up word by its analysis', () {
    late Directory dir;
    late Database db, hadith;
    late Content content;
    setUp(() async {
      SharedPreferences.setMockInitialValues({});
      dir = await Directory.systemTemp.createTemp('lookup_test');
      db = await notes.makeDb();
      hadith = await own.makeHadithDb(p.join(dir.path, 'hadith.sqlite'), db);
      await addWordForms(hadith);
      await db.execute('CREATE TABLE IF NOT EXISTS qac_label (kind TEXT, code TEXT, label TEXT)');
      content = await Content.forTest(db, await SharedPreferences.getInstance(), base.surahs, hadith: hadith);
    });
    tearDown(() async {
      await hadith.close();
      await db.close();
      await dir.delete(recursive: true);
    });

    test('its text as tapped, the analysis\'s root and a note that it was looked up', () async {
      final d = await content.word(lookupKey(7, wabikitabihi));
      expect(d.text, wabikitabihi);
      expect([for (final r in d.roots) r.$1], ['ktb']);
      expect(d.note, startsWith(lookupNote));
    });
  });

  group('tapping and selecting words', () {
    late Settings settings;
    setUp(() async {
      SharedPreferences.setMockInitialValues({});
      settings = await Settings.load();
    });

    Future<void> pump(WidgetTester tester, Widget body) async {
      tester.view.physicalSize = const Size(600, 1000);
      tester.view.devicePixelRatio = 1;
      addTearDown(tester.view.reset);
      await tester.pumpWidget(
        SettingsScope(
          settings: settings,
          child: MaterialApp(
            theme: themeFor(Palette.light, Brightness.light),
            home: Scaffold(body: body),
          ),
        ),
      );
    }

    // A finger held down long enough for the selection, then lifted (as Flutter's own tests of
    // SelectableRegion do; tester.longPressAt lifts too soon for it).
    Future<void> hold(WidgetTester tester, Offset at) async {
      await tester.pump();
      final g = await tester.startGesture(at, kind: PointerDeviceKind.touch);
      await tester.pump(const Duration(milliseconds: 600));
      await g.up();
      await tester.pumpAndSettle();
    }

    // Two words, right to left: kitab on the right, qala on the left.
    const paragraph = '$kitab $qala';

    testWidgets('a tap on a word gives that word, at once', (tester) async {
      final got = <String>[];
      await pump(
        tester,
        LookupArea(
          onWord: (_, w) => got.add(w),
          child: CustomScrollView(
            slivers: [
              ShamelaParagraphs(
                paragraphs: const [paragraph],
                style: const TextStyle(fontSize: 30),
                accent: Colors.green,
                onWord: (_, w) => got.add(w),
              ),
            ],
          ),
        ),
      );
      final p = tester.renderObject<RenderParagraph>(find.byType(RichText).first);
      final box = p.paintBounds;
      // the right end of the line (the first word) and the left end of its text (the second)
      final right = p.localToGlobal(Offset(box.right - 20, box.center.dy));
      final width = p.getMaxIntrinsicWidth(double.infinity);
      final left = p.localToGlobal(Offset(box.right - width + 10, box.center.dy));
      await tester.tapAt(right);
      await tester.pump();
      expect(got, [kitab]);
      await tester.tapAt(left);
      await tester.pump();
      expect(got, [kitab, qala]);
    });

    testWidgets('a footnote marker keeps its own tap', (tester) async {
      final words = <String>[], notesTapped = <String>[];
      await pump(
        tester,
        CustomScrollView(
          slivers: [
            ShamelaParagraphs(
              paragraphs: const ['$kitab (\u00AC1) $qala'],
              style: const TextStyle(fontSize: 30),
              accent: Colors.green,
              firstPage: '1:8',
              onNote: (page, n) => notesTapped.add('$page/$n'),
              onWord: (_, w) => words.add(w),
            ),
          ],
        ),
      );
      await tester.tap(find.byKey(const ValueKey('footnote_1:8_1')));
      await tester.pump();
      expect(notesTapped, ['1:8/1']);
      expect(words, isEmpty);
    });

    testWidgets('a long press selects a word; "Look up" in the menu gives it', (tester) async {
      final got = <String>[];
      await pump(
        tester,
        LookupArea(
          onWord: (_, w) => got.add(w),
          child: CustomScrollView(
            slivers: [
              ShamelaParagraphs(
                paragraphs: const [paragraph],
                style: const TextStyle(fontSize: 30),
                accent: Colors.green,
              ),
            ],
          ),
        ),
      );
      final p = tester.renderObject<RenderParagraph>(find.byType(RichText).first);
      await hold(tester, p.localToGlobal(Offset(p.paintBounds.right - 20, p.paintBounds.center.dy)));
      expect(find.text('Copy'), findsOneWidget);
      await tester.tap(find.text('Look up'));
      await tester.pumpAndSettle();
      expect(got, [kitab]);
      expect(find.text('Look up'), findsNothing);
    });

    test('"Look up" comes first in the menu, before the phone\'s own actions', () {
      final others = [
        ContextMenuButtonItem(onPressed: () {}, type: ContextMenuButtonType.copy),
        ContextMenuButtonItem(onPressed: () {}, label: 'Ask someone'),
      ];
      final items = lookupMenuItems(others, kitab, () {});
      expect(items.first.label, 'Look up');
      expect(items.skip(1), others);
      expect(lookupMenuItems(others, '', () {}), others);
    });

    testWidgets('a tap while a selection is showing only clears it', (tester) async {
      final got = <String>[];
      await pump(
        tester,
        LookupArea(
          onWord: (_, w) => got.add('menu'),
          child: CustomScrollView(
            slivers: [
              ShamelaParagraphs(
                paragraphs: const [paragraph],
                style: const TextStyle(fontSize: 30),
                accent: Colors.green,
                onWord: (_, w) => got.add(w),
              ),
            ],
          ),
        ),
      );
      final p = tester.renderObject<RenderParagraph>(find.byType(RichText).first);
      final at = p.localToGlobal(Offset(p.paintBounds.right - 20, p.paintBounds.center.dy));
      await hold(tester, at);
      expect(find.text('Look up'), findsOneWidget);
      await tester.tapAt(at);
      await tester.pumpAndSettle();
      expect(got, isEmpty);
      await tester.tapAt(at);
      await tester.pump();
      expect(got, [kitab]);
    });

    testWidgets('without a lookup, the menu only copies', (tester) async {
      await pump(
        tester,
        const LookupArea(
          onWord: null,
          child: Text(paragraph, textDirection: TextDirection.rtl, style: TextStyle(fontSize: 30)),
        ),
      );
      final p = tester.renderObject<RenderParagraph>(find.byType(RichText).first);
      await hold(tester, p.localToGlobal(Offset(p.paintBounds.right - 20, p.paintBounds.center.dy)));
      expect(find.text('Copy'), findsOneWidget);
      expect(find.text('Look up'), findsNothing);
    });
  });
}
