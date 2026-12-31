/// The pages of a passage in its print (the user, 2026-12-31: "890-891", for citations), and the windows with fields in
/// the strip that split screen and the keyboard leave.
library;

import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:mushaf_study/src/edits/label.dart';
import 'package:mushaf_study/src/edits/verifier.dart';
import 'package:mushaf_study/src/notes/page_span.dart';
import 'package:mushaf_study/src/notes/verse_groups.dart';

void main() {
  group('pages', () {
    test('read, written and said', () {
      for (final (text, said) in [
        ('890', 'p. 890'),
        ('890-891', 'pp. 890\u2013891'),
        ('3:5', 'vol. 3, p. 5'),
        ('3:5-7', 'vol. 3, pp. 5\u20137'),
        ('intro:5', 'introduction, p. 5'),
      ]) {
        expect('${PageSpan.parse(text)}', text);
        expect(PageSpan.label(text), said);
      }
      expect('${PageSpan.parse('5-5')}', '5');
      for (final bad in ['', '0', '891-890', '890-', '-890', '890\u2013891', 'v', '890-891-892', ' 890', '3:5-4:7']) {
        expect(PageSpan.parse(bad), isNull, reason: bad);
      }
    });

    test('of a commentary, from its first and last page', () {
      expect(PageSpan.between('1:2', '1:4'), '1:2-4');
      expect(PageSpan.between('5', '5'), '5');
      expect(PageSpan.between('5', null), '5');
      expect(PageSpan.between('1:9', '2:1'), '1:9', reason: 'it ends in another volume');
      expect(PageSpan.between(null, null), isNull);
    });

    // The same cases as test_page_spans.py.
    test('corrected', () {
      for (final (now, base, text, then) in [
        ('890', '890', '890-891', '890-891'),
        ('890-891', '890-891', '890', '890'),
        ('890-891', '890-891', '891-892', '891-892'),
        ('890-891', '889', '890-891', '890-891'),
        ('', '', '5', '5'),
        ('890', '889', '891', null),
        ('890-891', '889-890', '891', null),
        // of the app that knew only the first page: the last one stays
        ('890-891', '890', '889', '889-891'),
        ('890-891', '890', '891', '891'),
        ('890-891', '890', '892', '892'),
        ('3:5-7', '3:5', '3:4', '3:4-7'),
        ('3:5-7', '3:5', '4:1', '4:1'),
        ('889-891', '890', '889', '889-891'),
      ]) {
        expect(PageSpan.corrected(now, base, text), then, reason: '$now, $base to $text');
        expect(PageSpan.arrived(now, base, text), then == now, reason: '$now has $base to $text');
      }
      expect(PageSpan.arrived(null, '', '5'), isFalse);
    });
  });

  group('the box', () {
    /// Half the phone's screen, and the keyboard over most of it: 224 pixels are left, as on the user's phone.
    Future<Future<Object?>> open(WidgetTester tester, Future<Object?> Function(BuildContext) ask) async {
      tester.view.physicalSize = const Size(411, 460);
      tester.view.devicePixelRatio = 1;
      tester.view.viewInsets = const FakeViewPadding(bottom: 236);
      addTearDown(tester.view.reset);
      late BuildContext context;
      await tester.pumpWidget(
        MaterialApp(
          home: Builder(
            builder: (c) {
              context = c;
              return const Scaffold();
            },
          ),
        ),
      );
      final answer = ask(context);
      await tester.pumpAndSettle();
      return answer;
    }

    void expectSeen(WidgetTester tester, List<Finder> all) {
      for (final f in all) {
        expect(f.hitTestable(), findsOneWidget);
        final r = tester.getRect(f);
        expect(r.top >= 0 && r.bottom <= 224, isTrue, reason: '$f stands at $r');
      }
    }

    Finder key(String k) => find.byKey(ValueKey(k));

    testWidgets('asks for the first and the last page, in split screen too', (tester) async {
      final answer = await open(tester, (c) => askPage(c, '890', of: '23:97 \u00B7 Abdullah Yusuf Ali'));
      expectSeen(tester, [
        find.text('Pages in the print'),
        key('page_field'),
        key('page_last_field'),
        key('page_save'),
      ]);
      expect(tester.widget<TextField>(key('page_field')).controller!.text, '890');
      expect(tester.widget<TextField>(key('page_last_field')).controller!.text, '', reason: 'it is on one page');
      await tester.enterText(key('page_last_field'), '889');
      await tester.pump();
      expect(tester.widget<FilledButton>(key('page_save')).onPressed, isNull);
      await tester.enterText(key('page_last_field'), '891');
      await tester.pump();
      await tester.tap(key('page_save'));
      await tester.pumpAndSettle();
      expect(await answer, '890-891');
    });

    testWidgets('takes a range written into the first field', (tester) async {
      final answer = await open(tester, (c) => askPage(c, '889'));
      await tester.enterText(key('page_field'), '890-891');
      await tester.pump();
      await tester.tap(key('page_save'));
      await tester.pumpAndSettle();
      expect(await answer, '890-891');
    });

    testWidgets('has the volume of a commentary, and shortens a range', (tester) async {
      final answer = await open(tester, (c) => askPage(c, '3:5-7'));
      expectSeen(tester, [key('page_volume'), key('page_field'), key('page_last_field'), key('page_save')]);
      expect(tester.widget<TextField>(key('page_last_field')).controller!.text, '7');
      await tester.enterText(key('page_last_field'), '');
      await tester.pump();
      await tester.tap(key('page_save'));
      await tester.pumpAndSettle();
      expect(await answer, '3:5');
    });

    testWidgets('of a hadith asks for the starting page only', (tester) async {
      final answer = await open(tester, (c) => askPage(c, '1:10', onePage: true));
      expect(key('page_last_field'), findsNothing);
      await tester.enterText(key('page_field'), '10-11');
      await tester.pump();
      expect(tester.widget<FilledButton>(key('page_save')).onPressed, isNull);
      await tester.enterText(key('page_field'), '11');
      await tester.pump();
      await tester.tap(key('page_save'));
      await tester.pumpAndSettle();
      expect(await answer, '1:11');
    });

    testWidgets('the group of verses, the printed copy and the verifier are seen there too', (tester) async {
      await open(tester, (c) => askGroup(c, const SurahGroups(2, 7, {1, 5}), 6, of: '2:6'));
      expectSeen(tester, [key('group_first'), key('group_last'), key('group_save')]);
      await tester.pumpWidget(const SizedBox());
      await open(tester, (c) => askPrint(c, 'A print of 1938', of: '2:6'));
      expectSeen(tester, [key('print_field'), find.text('OK')]);
      await tester.pumpWidget(const SizedBox());
      await open(tester, (c) => askVerifier(c));
      expectSeen(tester, [key('verifier_name'), key('verifier_ok')]);
    });

    testWidgets('on the whole screen it has its usual size', (tester) async {
      await open(tester, (c) => askPage(c, '890'));
      final small = tester.getSize(find.byType(AlertDialog).first);
      tester.view.physicalSize = const Size(411, 915);
      tester.view.viewInsets = const FakeViewPadding(bottom: 300);
      await tester.pumpAndSettle();
      expect(tester.getSize(find.byType(AlertDialog).first).height, greaterThan(small.height));
      expect(tester.takeException(), isNull);
    });
  });
}
