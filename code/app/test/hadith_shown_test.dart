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
}
