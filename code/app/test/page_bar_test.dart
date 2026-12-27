import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:mushaf_study/src/page_bar.dart';
import 'package:mushaf_study/src/settings.dart';

/// The top bar on a phone-wide screen in the right-to-left app: arrow left, the title after it, buttons right.
void main() {
  Future<void> pump(WidgetTester tester, PageBar bar, {double text = 1}) async {
    tester.view.physicalSize = const Size(411, 900);
    tester.view.devicePixelRatio = 1;
    addTearDown(tester.view.reset);
    await tester.pumpWidget(
      MaterialApp(
        theme: themeFor(Palette.light, Brightness.light),
        builder: (context, child) => MediaQuery(
          data: MediaQuery.of(context).copyWith(textScaler: TextScaler.linear(text)),
          child: Directionality(textDirection: TextDirection.rtl, child: child!),
        ),
        home: Builder(
          builder: (context) => TextButton(
            onPressed: () => Navigator.of(context).push(MaterialPageRoute<void>(builder: (_) => Scaffold(appBar: bar))),
            child: const Text('open'),
          ),
        ),
      ),
    );
    await tester.tap(find.text('open'));
    await tester.pumpAndSettle();
  }

  final arrow = find.byKey(const ValueKey('back'));

  testWidgets('the arrow points left at the left edge and goes back', (tester) async {
    await pump(tester, const PageBar(title: Text('Settings')));
    expect(tester.getCenter(arrow).dx, lessThan(40));
    expect(
      Directionality.of(tester.element(find.byIcon(Icons.arrow_back))),
      TextDirection.ltr,
      reason: 'the arrow turns round in right-to-left text',
    );
    final gap = tester.getRect(find.text('Settings')).left - tester.getRect(find.byIcon(Icons.arrow_back)).right;
    expect(gap, inInclusiveRange(8, 24), reason: 'the title comes right after the arrow');
    await tester.tap(arrow);
    await tester.pumpAndSettle();
    expect(find.text('open'), findsOneWidget);
  });

  testWidgets('a long title has all the room up to the buttons', (tester) async {
    await pump(
      tester,
      PageBar(
        title: const Text('A title too long for any phone', overflow: TextOverflow.ellipsis),
        actions: [
          for (final i in [Icons.translate, Icons.text_fields]) IconButton(onPressed: () {}, icon: Icon(i)),
        ],
      ),
    );
    final title = tester.getRect(find.text('A title too long for any phone'));
    expect(title.left, closeTo(60, 1));
    expect(title.right, closeTo(tester.getRect(find.widgetWithIcon(IconButton, Icons.translate)).left, 8));
    expect(tester.getCenter(find.byIcon(Icons.text_fields)).dx, greaterThan(370));
  });

  for (final scale in [1.0, 2.0]) {
    testWidgets('words at the side are in the title\'s style and shrink to fit, text size $scale', (tester) async {
      await pump(
        tester,
        const PageBar(title: Text('Surah'), side: Text('Page 604')),
        text: scale,
      );
      expect(tester.takeException(), isNull);
      final side = tester.getRect(find.ancestor(of: find.text('Page 604'), matching: find.byType(FittedBox)));
      expect(side.right, closeTo(411 - 12, 1));
      expect(tester.getRect(find.text('Surah')).right, lessThan(side.left));
      expect(tester.getRect(find.text('Surah')).left, closeTo(60, 1));
      final style = DefaultTextStyle.of(tester.element(find.text('Page 604'))).style;
      expect(style.fontSize, barTitleStyle.fontSize);
    });
  }

  testWidgets('the first page has no arrow; what is under the bar keeps the page\'s direction', (tester) async {
    await pump(
      tester,
      const PageBar(
        title: Text('Library'),
        back: false,
        bottom: PreferredSize(preferredSize: Size.fromHeight(40), child: Text('below')),
      ),
    );
    expect(arrow, findsNothing);
    expect(Directionality.of(tester.element(find.text('below'))), TextDirection.rtl);
  });
}
