/// The ruku view group by group (the user, 2026-12-30): the verses that a translation's print sets as one flowing
/// text stand together, their translation as one paragraph under them.
library;

import 'dart:convert';
import 'dart:io';

import 'package:flutter/rendering.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:mushaf_study/src/contextual/commentary.dart';
import 'package:mushaf_study/src/contextual/contextual_screen.dart';
import 'package:mushaf_study/src/contextual/divisions.dart';
import 'package:mushaf_study/src/edits/overlay.dart';
import 'package:mushaf_study/src/edits/store.dart';
import 'package:mushaf_study/src/settings.dart';
import 'package:path/path.dart' as p;
import 'package:shared_preferences/shared_preferences.dart';
import 'package:sqflite_common_ffi/sqflite_ffi.dart';

import 'contextual_test.dart' as base;
import 'tafsir_test.dart' show tafsirDb;

void main() {
  late Directory dir;
  late Database db;
  late EditsStore store;
  late Settings settings;
  late SqlContextSource source;
  late List<(int, int)> opened;

  // contextual_test: ruku 2 is 2:1-5, ruku 3 is 2:6-10. The groups of en.sahih: 5-7 runs over the end of ruku 2.
  setUp(() async {
    SharedPreferences.setMockInitialValues({});
    settings = await Settings.load();
    dir = await Directory.systemTemp.createTemp('contextual_groups_test');
    db = await base.makeDb();
    await db.execute(
      'CREATE TABLE quran_translation_group (edition_id TEXT, surah_no INTEGER, first_ayah INTEGER, last_ayah INTEGER)',
    );
    for (final (s, a, b) in [(1, 1, 1), (1, 2, 7), (2, 1, 1), (2, 2, 4), (2, 5, 7), (2, 8, 10)]) {
      await db.insert('quran_translation_group', {
        'edition_id': 'en.sahih',
        'surah_no': s,
        'first_ayah': a,
        'last_ayah': b,
      });
    }
    await db.update('quran_translation_text', {
      'text': 'sahih <i>two</i> 2:2',
    }, where: "edition_id = 'en.sahih' AND surah_no = 2 AND ayah_no = 2");
    source = SqlContextSource(db, base.surahs);
    store = await EditsStore.open(p.join(dir.path, 'edits.sqlite'), factory: databaseFactoryFfiNoIsolate);
    await store.setVerifier(const Verifier('tester', 'A Tester'));
    await store.setPrint('en.sahih', 'S 1997');
    opened = [];
  });
  tearDown(() async {
    Edits.current = Edits.none;
    await store.close();
    await db.close();
    await dir.delete(recursive: true);
  });

  Future<void> settle(WidgetTester tester) async {
    for (var i = 0; i < 3; i++) {
      await tester.runAsync(() => Future<void>.delayed(const Duration(milliseconds: 40)));
      await tester.pumpAndSettle();
    }
  }

  Future<void> pump(
    WidgetTester tester, {
    int unit = 2,
    int? ayah,
    double height = 1800,
    CommentarySource? commentary,
  }) async {
    await tester.runAsync(() async => Edits.current = await Edits.open(db, store));
    tester.view.physicalSize = Size(500, height);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.reset);
    final division = (await tester.runAsync(source.divisions))!.first;
    await tester.pumpWidget(
      SettingsScope(
        settings: settings,
        child: MaterialApp(
          theme: themeFor(Palette.light, Brightness.light),
          builder: (context, child) => Directionality(textDirection: TextDirection.rtl, child: child!),
          home: ContextualScreen(
            key: UniqueKey(),
            source: source,
            division: division,
            unit: unit,
            ayah: ayah,
            commentary: commentary,
            openVerse: (context, s, a, d) async {
              opened.add((s, a));
              return null;
            },
          ),
        ),
      ),
    );
    await settle(tester);
  }

  /// What stands for a verse's raised number in the text of its paragraph.
  const verse = '\uFFFC\u2060';

  Finder key(String k) => find.byKey(ValueKey(k));
  Finder text(String s) => find.text(s, findRichText: true);

  /// The colour of the stretch [s] of a text on the screen.
  TextStyle styleOf(WidgetTester tester, String s) {
    TextStyle? found;
    for (final t in tester.renderObjectList<RenderParagraph>(find.byType(RichText))) {
      t.text.visitChildren((span) {
        if (span is TextSpan && span.text == s) found = span.style;
        return found == null;
      });
    }
    return found!;
  }

  testWidgets('each group: its Arabic together, then its translation as one paragraph', (tester) async {
    await pump(tester);
    final arabic = [text('w2.1 (1)'), text('w2.2 (2) w2.3 (3) w2.4 (4)'), text('w2.5 (5) w2.6 (6) w2.7 (7)')];
    final english = [
      text('${verse}sahih 2:1'),
      text('${verse}sahih two 2:2 ${verse}sahih 2:3 ${verse}sahih 2:4'),
      text('${verse}sahih 2:5 ${verse}sahih 2:6 ${verse}sahih 2:7'),
    ];
    final tops = [
      for (var i = 0; i < 3; i++) ...[tester.getTopLeft(arabic[i]).dy, tester.getTopLeft(english[i]).dy],
    ];
    expect(tops, [...tops]..sort());
    for (var a = 1; a <= 7; a++) {
      expect(find.text('$a'), findsOneWidget, reason: 'the number before verse $a');
    }
    expect(styleOf(tester, 'two').fontStyle, FontStyle.italic);
    expect(text('verses 2\u20134'), findsOneWidget);
    expect(text('verse 1'), findsOneWidget);
    expect(find.text('Saheeh International'), findsNothing, reason: 'the only translation is not named');
    expect(text('sahih 1:1'), findsOneWidget, reason: 'the basmala before the surah');
  });

  testWidgets('a group over the end of a ruku is whole in both, the other ruku\'s verses faint', (tester) async {
    await pump(tester);
    expect(find.text('Verses 6\u20137 belong to the next ruku'), findsOneWidget);
    expect(styleOf(tester, 'sahih 2:5').color!.a, 1);
    expect(styleOf(tester, 'sahih 2:6').color!.a, closeTo(0.45, 0.01));
    expect(styleOf(tester, 'w2.7').color!.a, closeTo(0.45, 0.01));
    await pump(tester, unit: 3);
    expect(find.text('Verse 5 belongs to the previous ruku'), findsOneWidget);
    expect(styleOf(tester, 'w2.5').color!.a, closeTo(0.45, 0.01));
    expect(styleOf(tester, 'sahih 2:6').color!.a, 1);
    expect(text('w2.8 (8) w2.9 (9) w2.10 (10)'), findsOneWidget);
    // The ruku itself is still its own five verses.
    await tester.tap(key('verify_unit'));
    await settle(tester);
    expect(find.text('5 verses'), findsOneWidget);
  });

  testWidgets('a tap on a verse, in the Arabic or in the paragraph, opens it', (tester) async {
    await pump(tester);
    await tester.tapOnText(find.textRange.ofSubstring('w2.3'));
    await settle(tester);
    await tester.tapOnText(find.textRange.ofSubstring('sahih 2:7'));
    await settle(tester);
    await tester.tap(find.byKey(const ValueKey('cx_ayah_2:1')));
    await settle(tester);
    expect(opened, [(2, 3), (2, 7), (2, 1)]);
  });

  testWidgets('the first touch after a search takes the colour away and still opens the verse', (tester) async {
    for (final (at, down) in [('w2.3', true), ('sahih 2:3', true), ('w2.3', false)]) {
      opened.clear();
      await pump(tester, ayah: 9); // 2:3
      expect(styleOf(tester, 'w2.3').backgroundColor, isNotNull);
      final all = tester.renderObject<RenderParagraph>(
        find.byWidgetPredicate((w) => w is RichText && w.text.toPlainText().contains(at)),
      );
      final i = all.text.toPlainText().indexOf(at) + 2;
      final box = all.getBoxesForSelection(TextSelection(baseOffset: i, extentOffset: i + 1)).first.toRect();
      final finger = await tester.startGesture(all.localToGlobal(box.center));
      // A finger stays down for some frames; the page is drawn again meanwhile.
      if (down) await tester.pump(const Duration(milliseconds: 80));
      await finger.up();
      await settle(tester);
      expect(opened, [(2, 3)], reason: '$at, held: $down');
    }
  });

  testWidgets('a verse far down in a long group is scrolled to and has its colour', (tester) async {
    await db.update('mushaf_word', {'text': List.filled(300, 'x').join(' ')}, where: "text = 'w2.9'");
    await pump(tester, unit: 3, ayah: 16, height: 500); // 2:10
    final all = find.byWidgetPredicate((w) => w is RichText && w.text.toPlainText().contains('w2.10'));
    final render = tester.renderObject<RenderParagraph>(all);
    final at = render.text.toPlainText().indexOf('w2.10');
    final box = render.getBoxesForSelection(TextSelection(baseOffset: at, extentOffset: at + 1)).first.toRect();
    final y = render.localToGlobal(box.topLeft).dy;
    expect(y, inInclusiveRange(0, 450));
    expect(render.localToGlobal(Offset.zero).dy, lessThan(0), reason: 'the group begins above the screen');
    expect(styleOf(tester, 'w2.10').backgroundColor, isNotNull);
    expect(styleOf(tester, 'w2.8').backgroundColor, isNull);
  });

  testWidgets('a group is verified in one go, and a corrected group is shown at once', (tester) async {
    await pump(tester);
    await tester.tap(key('group_menu_en.sahih_2:2'));
    await settle(tester);
    await tester.tap(find.text('Verified against the print'));
    await settle(tester);
    final waiting = (await tester.runAsync(store.waiting))!;
    expect(
      [for (final e in waiting) (e.place, e.verified, e.print)],
      [
        for (final a in [2, 3, 4]) ('2:$a', true, 'S 1997'),
      ],
    );
    expect(find.text('Verified'), findsOneWidget);
    await tester.tap(key('group_menu_en.sahih_2:2'));
    await settle(tester);
    expect(find.text('Verified against the print'), findsNothing);
    await tester.tap(find.text('Correct the group of verses'));
    await settle(tester);
    await tester.enterText(key('group_last'), '5');
    await settle(tester);
    await tester.tap(key('group_save'));
    await settle(tester);
    expect(text('w2.2 (2) w2.3 (3) w2.4 (4) w2.5 (5)'), findsOneWidget);
    expect(find.text('3 of 4 verified'), findsOneWidget);
    expect(find.textContaining('next ruku'), findsNothing, reason: 'the ruku ends with a group now');
    expect(find.textContaining('w2.6', findRichText: true), findsNothing);
    // A group corrected to go further than before brings the verses it needs.
    await tester.tap(key('group_menu_en.sahih_2:2'));
    await settle(tester);
    await tester.tap(find.text('Correct the group of verses'));
    await settle(tester);
    await tester.enterText(key('group_last'), '8');
    await settle(tester);
    await tester.tap(key('group_save'));
    await settle(tester);
    expect(text('w2.2 (2) w2.3 (3) w2.4 (4) w2.5 (5) w2.6 (6) w2.7 (7) w2.8 (8)'), findsOneWidget);
    expect(find.text('Verses 6\u20138 belong to the next ruku'), findsOneWidget);
  });

  testWidgets('several translations: the one with groups first, the others verse by verse', (tester) async {
    settings.contextTranslations = const ['en.arberry', 'en.sahih', 'ur.x'];
    await pump(tester);
    double top(Finder f) => tester.getTopLeft(f).dy;
    final tops = [
      top(text('w2.2 (2) w2.3 (3) w2.4 (4)')),
      top(text('${verse}sahih two 2:2 ${verse}sahih 2:3 ${verse}sahih 2:4')),
      for (final a in [2, 3, 4]) ...[top(find.text('Verse $a')), top(text('pick 2:$a')), top(text('urdu 2:$a'))],
    ];
    expect(tops, [...tops]..sort());
    expect(key('passage_menu_${translationKind}_en.arberry_2:3_'), findsOneWidget, reason: 'each keeps its menu');
    // Without that translation, ayah by ayah as before.
    settings.contextTranslations = const ['en.arberry'];
    await settle(tester);
    expect(key('cx_ayah_2:3'), findsOneWidget);
    expect(text('3. pick 2:3'), findsOneWidget);
    expect(text('w2.6 (6)'), findsNothing);
  });

  group('the commentary printed with a translation', () {
    late Database tafsir;
    late CommentarySource commentary;
    late List<(int, int)> quoted;

    // c, in English: 2:1-4, two comments on 2:5-7, 2:8-10. u, in Urdu: one on all.
    setUp(() async {
      tafsir = await tafsirDb();
      for (final (id, language, passages) in [
        (
          'c',
          'en',
          [(1, 4, '1-4', '3', '5'), (5, 6, '5-6', '6', '6'), (7, 7, '7', '6', '7'), (8, 10, '8-10', '8', '8')],
        ),
        ('u', 'ur', [(1, 10, '1-10', '30', '31')]),
      ]) {
        await tafsir.insert('tafsir_edition', {
          'edition_id': id,
          'work': 'w',
          'title': 'Work $id',
          'author': 'Author C',
          'print': 'C 2016',
          'source': 's',
          'shamela_id': '',
          'ayahs_by': '',
          'left_out': '',
          'about': jsonEncode({'language': language}),
        });
        for (final (i, (a, b, ayahs, p1, p2)) in passages.indexed) {
          await tafsir.insert('tafsir_passage', {
            'edition_id': id,
            'place': '2:$ayahs',
            'seq': i + 1,
            'surah': 2,
            'first_ayah': a,
            'last_ayah': b,
            'first_page': p1,
            'last_page': p2,
            'text': '<p>$id on $ayahs, <quran ref="/1/2">quoted</quran></p><p>More of it.</p>',
            'kind': 'ayahs',
          });
          for (var n = a; n <= b; n++) {
            await tafsir.insert('tafsir_ayah', {
              'edition_id': id,
              'surah': 2,
              'ayah': n,
              'place': '2:$ayahs',
              'how': 'passage',
            });
          }
        }
      }
      quoted = [];
      commentary = CommentarySource(
        () async => tafsir,
        editions: const {'en.sahih': 'c', 'ur.x': 'u'},
        onAyah: (context, s, a) => quoted.add((s, a)),
      );
    });
    tearDown(() => tafsir.close());

    testWidgets('has a link under each group for each comment on it, with its verses and pages', (tester) async {
      await pump(tester, commentary: commentary);
      double top(Finder f) => tester.getTopLeft(f).dy;
      final wide = find.text('Commentary on verses 1\u20134 \u00B7 pp. 3\u20135');
      expect(wide, findsNWidgets(2), reason: 'the comment is on two groups: 2:1 and 2:2-4');
      final tops = [
        top(text('${verse}sahih 2:1')),
        top(wide.first),
        top(text('${verse}sahih two 2:2 ${verse}sahih 2:3 ${verse}sahih 2:4')),
        top(wide.last),
        top(text('${verse}sahih 2:5 ${verse}sahih 2:6 ${verse}sahih 2:7')),
        top(find.text('Commentary on verses 5\u20136 \u00B7 p. 6')),
        top(find.text('Commentary on verse 7 \u00B7 pp. 6\u20137')),
      ];
      expect(tops, [...tops]..sort());
      expect(key('cx_comment_c_2:8-10'), findsNothing, reason: 'on the next ruku');
    });

    testWidgets('opens in a window, with its own page and its own mark', (tester) async {
      await tester.runAsync(() => store.setPrint('c', 'C 2016'));
      await pump(tester, commentary: commentary);
      await tester.tap(key('cx_comment_c_2:5-6'));
      await settle(tester);
      expect(opened, isEmpty, reason: 'the verse does not open');
      final sheet = key('comment_sheet');
      expect(sheet, findsOneWidget);
      expect(find.text('Commentary  \u00B7  Surah 2, ayahs 5\u20136'), findsOneWidget);
      expect(find.textContaining('c on 5-6', findRichText: true), findsOneWidget);
      expect(find.descendant(of: sheet, matching: find.text('p. 6')), findsOneWidget);
      await tester.tap(key('qul_quote_0_1_2'));
      expect(quoted, [(1, 2)]);

      await tester.tap(key('passage_menu_${tafsirKind}_c_2:5-6_'));
      await settle(tester);
      await tester.tap(find.text('Correct the page number'));
      await settle(tester);
      await tester.enterText(key('page_field'), '5');
      await tester.enterText(key('page_last_field'), '6');
      await settle(tester);
      await tester.tap(key('page_save'));
      await settle(tester);
      expect(find.descendant(of: sheet, matching: find.text('pp. 5\u20136')), findsOneWidget);

      await tester.tap(key('verify_at_end'));
      await settle(tester);
      expect(find.textContaining('Verified by A Tester').hitTestable(), findsOneWidget, reason: 'over the window');
      expect(
        [for (final e in (await tester.runAsync(store.waiting))!) (e.kind, e.editionId, e.place, e.verified)],
        [(pageKind, 'c', '2:5-6', false), (tafsirKind, 'c', '2:5-6', true)],
        reason: 'no verse is marked with it',
      );
      Navigator.of(tester.element(sheet)).pop();
      await settle(tester);
      expect(find.text('Commentary on verses 5\u20136 \u00B7 pp. 5\u20136'), findsOneWidget);
      expect(
        find.descendant(of: key('cx_comment_c_2:5-6'), matching: find.byIcon(Icons.verified_outlined)),
        findsOneWidget,
      );
      expect(find.byIcon(Icons.verified_outlined), findsNWidgets(2), reason: 'that link and the button of the ruku');
    });

    testWidgets('in two languages each is named; a translation without one has no link', (tester) async {
      settings.contextTranslations = const ['en.sahih', 'ur.x', 'en.arberry'];
      await pump(tester, commentary: commentary);
      expect(find.text('English commentary on verses 1\u20134 \u00B7 pp. 3\u20135'), findsNWidgets(2));
      expect(find.text('Urdu commentary on verses 1\u201310 \u00B7 pp. 30\u201331'), findsNWidgets(3));
      // A build without commentaries.
      await pump(tester, commentary: CommentarySource(() async => null, editions: const {'en.sahih': 'c'}));
      expect(find.textContaining('ommentary on'), findsNothing);
    });
  });

  testWidgets('a verse with a note keeps its marker: its group is set verse by verse', (tester) async {
    await db.update('quran_translation_text', {
      'text': 'noted[^1] 2:3',
    }, where: "edition_id = 'en.sahih' AND surah_no = 2 AND ayah_no = 3");
    await pump(tester);
    expect(key('note_en.sahih_2:3_1'), findsOneWidget);
    expect(text('2. sahih two 2:2'), findsOneWidget);
    expect(text('w2.2 (2) w2.3 (3) w2.4 (4)'), findsOneWidget);
  });
}
