// The setting that hides the numbers and marks the copy or the print puts in a hadith's text (issue 104; the
// user, 2026-12-26): on by default, the stored words and their positions unchanged. Made-up words only.
import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:mushaf_study/src/content.dart';
import 'package:mushaf_study/src/hadith_shown.dart';
import 'package:mushaf_study/src/settings.dart';
import 'package:shared_preferences/shared_preferences.dart';

const mim = '\u0645';
const qal = '\u0642\u0627\u0644', naam = '\u0646\u0639\u0645', sura = '\u0628\u0642\u0631\u0629';
const n2416 = '\u0662\u0664\u0661\u0666', n2 = '\u0662', n219 = '\u0662\u0661\u0669';

HadithWord w(int position, String text, [String pre = '', String post = '', String part = '']) =>
    HadithWord.parse(position, '$text\t$pre\t$post\t$part\t');

void main() {
  test("a hadith's words cut where the print starts a new line; hidden marks keep their index", () {
    HadithWord w(int p) => HadithWord(p, 'x$p', '', '', 'matn', null, 'x$p');
    final words = <HadithWord?>[w(1), w(2), null, w(4), w(5)];
    expect(
      [
        for (final para in hadithParagraphs(words, {4})) [for (final (i, x) in para) (i, x.position)],
      ],
      [
        [(0, 1), (1, 2)],
        [(3, 4), (4, 5)],
      ],
    );
    expect(hadithParagraphs(words, {}).length, 1);
    expect(hadithParagraphs(words, {1}).length, 1); // never an empty paragraph first
  });

  test('a key N-2 says the print numbers it N; other keys say nothing', () {
    expect(
      keyNote('nasai:5564-2'),
      'The print numbers this hadith 5564, as it does the one before it; here it is 5564-2.',
    );
    expect(keyNote('tirmidhi:1322m'), '');
    expect(keyNote('bukhari:12'), '');
  });

  test("a further chain's mim and its numbers are a mark; a word is not", () {
    expect(isPrintMark(w(1, mim, '', ' - ($n2416)')), isTrue); // m - (2416)
    expect(isPrintMark(w(1, mim, '$n2 ', ' - ($n2416)')), isTrue); // 2 m - (2416)
    expect(isPrintMark(w(5, mim, '(', ') -')), isTrue); // Bukhari's (m)
    expect(isPrintMark(w(5, mim)), isFalse); // a lone letter with nothing around it stays
    expect(isPrintMark(w(1, qal, '[[', ' 3722]]')), isTrue); // the copy's [[repeated 3722]]
    expect(isPrintMark(w(1, qal, '', ':')), isFalse);
  });

  test('numbers and footnote marks leave the punctuation; verse references stay', () {
    expect(withoutPrintNumbers('. ($n2416) -'), '.'); // a hadith number inside the text
    expect(withoutPrintNumbers('. (1333) -'), '.');
    expect(withoutPrintNumbers(' (2914/ 2913)'), '');
    expect(withoutPrintNumbers(' (\u00AC1)\u060C'), '\u060C'); // a footnote mark before an Arabic comma
    expect(withoutPrintNumbers('] (\u00AC\u0662)'), ']');
    expect(withoutPrintNumbers('\u00BB 4290 -'), '\u00BB'); // "202 - wa-qalat"
    expect(withoutPrintNumbers(' [428] [430]-'), ''); // Malik's numbers
    expect(withoutPrintNumbers(': $n219]'), ': $n219]'); // [al-Baqara: 219]
    expect(withoutPrintNumbers('/ 24]'), '/ 24]'); // Muslim's [4 /al-Nisa'/ 24]
    expect(withoutPrintNumbers('.'), '.');
  });

  test('a hidden mark keeps every position; the number before it goes with it', () {
    final words = [w(1, qal, '', '. 4931'), w(2, mim, '(', ') -'), w(3, naam, '', ': $n219]', 'm'), w(4, sura)];
    final shown = withoutPrintMarks(words);
    expect(shown.length, 4);
    expect(shown[1], isNull);
    expect(shown[0]!.post, '.');
    expect([for (final s in shown) s?.position], [1, null, 3, 4]);
    expect(shown[2]!.post, ': $n219]');
    expect(shown[2]!.isIsnad, isFalse);
    expect(identical(shown[3], words[3]), isTrue); // nothing to clean: the same word
  });

  testWidgets('on by default; the switch turns it off and the choice is kept', (tester) async {
    SharedPreferences.setMockInitialValues({});
    final settings = await Settings.load();
    expect(settings.hidePrintMarks, isTrue);
    await tester.pumpWidget(
      SettingsScope(
        settings: settings,
        child: const MaterialApp(home: Material(child: HadithMarksControl())),
      ),
    );
    await tester.tap(find.byKey(const ValueKey('hide_print_marks')));
    await tester.pump();
    expect(settings.hidePrintMarks, isFalse);
    expect((await SharedPreferences.getInstance()).getBool('hide_print_marks'), isFalse);
  });
  // the user, 2026-12-27: Muslim's and al-Nasa'i's books under a Bismillah and a number, the heading bracketed
  test("the lists' titles: no Bismillah, no printed number, no brackets around the whole heading", () {
    const kitab = '\u0643\u062A\u0627\u0628', bab = '\u0628\u0627\u0628';
    const bismillah =
        '\u0628\u0633\u0645 \u0627\u0644\u0644\u0647 \u0627\u0644\u0631\u062D\u0645\u0646 '
        '\u0627\u0644\u0631\u062D\u064A\u0645';
    const vowelled =
        '\u0628\u0650\u0633\u0652\u0645\u0650 \u0671\u0644\u0644\u0651\u064E\u0647\u0650 '
        '\u0627\u0644\u0631\u0651\u064E\u062D\u0652\u0645\u064E\u0670\u0646\u0650 '
        '\u0627\u0644\u0631\u0651\u064E\u062D\u0650\u064A\u0645\u0650';
    expect(listTitle('$bismillah. \u0663 - ($kitab $qal)'), '$kitab $qal'); // Muslim
    expect(listTitle('$bismillah. \u0662 - $kitab $naam'), '$kitab $naam');
    expect(listTitle('\uFDFD [\u0663\u0665] $kitab: $naam'), '$kitab: $naam'); // al-Nasa'i
    expect(listTitle('[\u0661] $kitab $naam'), '$kitab $naam');
    expect(listTitle('[$qal $naam]'), '$qal $naam'); // Ibn Majah's preface
    expect(listTitle('\uFDFD $bab $qal'), '$bab $qal'); // Bukhari's first chapter of a book
    expect(listTitle('$vowelled $bab $qal'), '$bab $qal');
    expect(listTitle('$kitab $qal ($naam)'), '$kitab $qal ($naam)'); // brackets inside stay
    expect(listTitle('($qal) $kitab ($naam)'), '($qal) $kitab ($naam)');
    expect(listTitle('$bab @QB@$qal@QE@'), '$bab $qal'); // the digitisation's Quran markers, as before
    expect(listTitle(''), '');
  });

  // the user, 2026-12-29: Musnad Ahmad's headings cite the editors' footnotes, "(1)" printed raised; the lists
  // leave out the marks a heading cites (and then a heading bracketed whole loses its brackets: book 12)
  test("the lists' titles leave out the footnote marks the heading cites, and only those", () {
    const kitab = '\u0643\u062A\u0627\u0628', one = '\u0661';
    expect(listTitle('[$qal $naam] ($one)', marks: ['1']), '$qal $naam');
    expect(listTitle('$kitab $qal ($one)', marks: ['1']), '$kitab $qal');
    expect(listTitle('$kitab ( $one ) $qal ($n2)', marks: ['1', '2']), '$kitab $qal');
    expect(listTitle('$kitab $qal (1)', marks: ['1']), '$kitab $qal'); // Western digits too
    expect(listTitle('$kitab $qal ($n2)', marks: ['1']), '$kitab $qal ($n2)'); // a mark it does not cite stays
    expect(listTitle('[$qal $naam] ($one)'), '[$qal $naam] ($one)'); // no marks: as before
    final pieces = headingPieces('$kitab ($one) $qal', ['1']);
    expect(pieces, [(kitab, false), (' ($one)', true), (' $qal', false)]);
    expect(pieces.map((p) => p.$1).join(), '$kitab ($one) $qal'); // the title whole
    expect(westernDigits('\u0661\u0662\u06F3'), '123');
  });

  testWidgets('the isnad is fainter than the text, and less faint on dark paper (the user, 2026-12-27)', (
    tester,
  ) async {
    final colours = <Palette, Color>{};
    for (final (pal, brightness) in [
      (Palette.light, Brightness.light),
      (Palette.dark, Brightness.dark),
      (Palette.blue, Brightness.dark),
    ]) {
      await tester.pumpWidget(
        MaterialApp(
          key: ValueKey(pal), // a new app for each: the theme is not animated from the one before
          theme: themeFor(pal, brightness),
          home: Builder(
            builder: (context) {
              colours[pal] = isnadColour(context);
              return const SizedBox();
            },
          ),
        ),
      );
    }
    expect(colours[Palette.light]!.a, closeTo(0.65, 0.01));
    expect(colours[Palette.dark]!.a, closeTo(0.78, 0.01));
    expect(colours[Palette.blue]!.a, closeTo(0.78, 0.01));
    expect(colours[Palette.blue]!.withValues(alpha: 1), Palette.blue.ink);
  });
}
