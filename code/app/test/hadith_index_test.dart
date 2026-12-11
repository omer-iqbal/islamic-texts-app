import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:mushaf_study/src/content.dart';
import 'package:mushaf_study/src/hadith_index.dart';
import 'package:mushaf_study/src/settings.dart';
import 'package:shared_preferences/shared_preferences.dart';

const _bab = '\u0628\u0627\u0628';

void main() {
  test('chapters: position of the first hadith, count, number range; empty chapters kept', () {
    final chapters = HadithChapter.place(
      [(10, null, '$_bab 1'), (11, null, '$_bab 2'), (12, '3', ''), (13, null, '$_bab 4')],
      [(10, '1'), (10, '2'), (12, null), (12, '3'), (13, '5'), (13, '4')],
    );
    expect(
      [for (final c in chapters) (c.chapterNo, c.index, c.count, c.first, c.last)],
      [
        (10, 0, 2, '1', '2'),
        (11, null, 0, null, null),
        (12, 2, 2, '3', '3'),
        (13, 4, 2, '5', '4'), // reading order, as the book's range
      ],
    );
  });

  testWidgets('a book opens at its start; its arrow lists the chapters, which open at theirs', (tester) async {
    SharedPreferences.setMockInitialValues({});
    final settings = await Settings.load();
    const books = [
      HadithBook(1, '1', 'b1', 'Revelation', 7, '1', '7'),
      HadithBook(2, '2', 'b2', 'Belief', 3, '8', '10'),
    ];
    final asked = <int>[];
    final opened = <(int, int)>[];
    await tester.pumpWidget(
      MaterialApp(
        theme: themeFor(Palette.light, Brightness.light),
        home: SettingsScope(
          settings: settings,
          child: Scaffold(
            body: BookIndex(
              books: books,
              chapters: (b) async {
                asked.add(b.bookNo);
                return const [
                  HadithChapter(5, null, '$_bab a', 0, 4, '1', '4'),
                  HadithChapter(6, null, '$_bab b', null, 0, null, null),
                  HadithChapter(7, null, '$_bab c', 4, 3, '5', '7'),
                ];
              },
              onOpen: (b, i) => opened.add((b.bookNo, i)),
            ),
          ),
        ),
      ),
    );
    expect(find.byKey(const ValueKey('chapter_5')), findsNothing);

    await tester.tap(find.byKey(const ValueKey('book_2')));
    expect(opened, [(2, 0)]);

    await tester.tap(find.byKey(const ValueKey('chapters_1')));
    await tester.pumpAndSettle();
    expect(asked, [1]);
    expect(find.byKey(const ValueKey('chapter_5')), findsOneWidget);
    expect(find.textContaining('no hadith of its own'), findsOneWidget);

    await tester.tap(find.byKey(const ValueKey('chapter_7')));
    await tester.tap(find.byKey(const ValueKey('chapter_6'))); // no hadith: nothing to open
    expect(opened, [(2, 0), (1, 4)]);

    // closing hides the chapters; opening again uses the ones already loaded
    await tester.tap(find.byKey(const ValueKey('chapters_1')));
    await tester.pumpAndSettle();
    expect(find.byKey(const ValueKey('chapter_5')), findsNothing);
    await tester.tap(find.byKey(const ValueKey('chapters_1')));
    await tester.pumpAndSettle();
    expect(find.byKey(const ValueKey('chapter_5')), findsOneWidget);
    expect(asked, [1]);
  });
}
