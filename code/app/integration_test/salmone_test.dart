// Salmone's dictionary from the Word screen, on the phone and with the real
// databases: from a Quran word (2:2:2, root ktb) and from a hadith word
// (the first word of Bukhari 1, root Hdv). Run by check.ps1 -Phone.
import 'package:flutter_test/flutter_test.dart';
import 'package:integration_test/integration_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:mushaf_study/src/app.dart';
import 'package:mushaf_study/src/mushaf_choice/edition.dart';
import 'package:mushaf_study/src/salmone.dart';

import 'perf_test.dart' show closeTop, openSurah, pumpUntil, settle, tapWord, useMushaf;

/// On a Word screen: expects Salmone's own entry for the word, opens the article of
/// [root] from it, with that entry marked, and closes both.
Future<void> checkSalmone(WidgetTester tester, String root) async {
  final button = find.byKey(ValueKey('salmone_$root'));
  await pumpUntil(tester, find.byKey(const ValueKey('word')));
  await settle(tester);
  await tester.scrollUntilVisible(
    button,
    300,
    scrollable: find.descendant(of: find.byKey(const ValueKey('word')), matching: find.byType(Scrollable)).first,
    maxScrolls: 200,
  );
  await settle(tester);
  final section = tester.widget<SalmoneWordSection>(find.byType(SalmoneWordSection));
  expect(section.passages, isNotEmpty);
  expect(section.passages!.first.isPhrase, isFalse);
  await tester.tap(button);
  await pumpUntil(tester, find.byKey(const ValueKey('salmone')));
  await settle(tester);
  final view = tester.widget<SalmoneView>(find.byType(SalmoneView));
  expect(view.entries!.first.passages.length, greaterThan(5));
  final ids = {
    for (final e in view.entries!)
      for (final p in e.passages) p.$1,
  };
  expect(view.marked, isNotEmpty);
  expect(ids.containsAll(view.marked), isTrue);
  // it opens at the word's first passage, not at the article's top
  final first = [
    for (final e in view.entries!)
      for (final p in e.passages)
        if (view.marked.contains(p.$1)) p.$1,
  ].first;
  expect(find.byKey(ValueKey('salmone_passage_$first')), findsOneWidget);
  await closeTop(tester); // the dictionary
  await closeTop(tester); // the word
}

void main() {
  final binding = IntegrationTestWidgetsFlutterBinding.ensureInitialized();
  binding.framePolicy = LiveTestWidgetsFlutterBindingFramePolicy.fullyLive;

  testWidgets('Salmone opens from a Quran word and from a hadith word', (tester) async {
    await tester.pumpWidget(StudyApp(settings: await useMushaf(MushafEdition.madinah)));
    await pumpUntil(tester, find.byKey(const ValueKey('home_quran')));
    await settle(tester);

    await tester.tap(find.byKey(const ValueKey('home_quran')));
    await pumpUntil(tester, find.byKey(const ValueKey('surah_2')));
    await openSurah(tester, 2, '2:2:2');
    await tapWord(tester, '2:2:2');
    await pumpUntil(tester, find.byKey(const ValueKey('vw_2:2:2')));
    await settle(tester);
    await tester.tap(find.byKey(const ValueKey('vw_2:2:2')));
    await checkSalmone(tester, 'ktb');
    await closeTop(tester); // the verse
    await closeTop(tester); // the mushaf
    await closeTop(tester); // the surah list

    await tester.tap(find.byKey(const ValueKey('home_category_hadith')));
    await pumpUntil(tester, find.byKey(const ValueKey('home_bukhari')));
    await settle(tester);
    await tester.tap(find.byKey(const ValueKey('home_bukhari')));
    await pumpUntil(tester, find.byKey(const ValueKey('book_1')));
    await settle(tester);
    await tester.tap(find.byKey(const ValueKey('book_1')));
    await pumpUntil(tester, find.byKey(const ValueKey('hw_bukhari:1#1')));
    await settle(tester);
    await tester.tap(find.byKey(const ValueKey('hw_bukhari:1#1')));
    await checkSalmone(tester, 'Hdv');
  });
}
