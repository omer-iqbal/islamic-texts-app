import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:mushaf_study/src/arabic.dart';
import 'package:mushaf_study/src/lane_html.dart';
import 'package:mushaf_study/src/search.dart';

void main() {
  group('search', () {
    test('verse in ASCII and Arabic-Indic digits', () {
      for (final s in ['2:255', ' 2 : 255 ', '\u0662:\u0662\u0665\u0665']) {
        final q = Query.parse(s);
        expect(q, isA<VerseQuery>());
        expect(((q as VerseQuery).surah, q.ayah), (2, 255));
      }
    });
    test('page', () {
      for (final s in ['p 50', 'P50', 'page 50', '\u0635 \u0665\u0660']) {
        expect((Query.parse(s) as PageQuery).page, 50, reason: s);
      }
    });
    test('surah number and name', () {
      expect((Query.parse('36') as SurahQuery).surah, 36);
      expect(Query.parse('Yasin'), isA<NameQuery>());
    });
    test('matching forms', () {
      expect(latinMatch('Al-Baqarah'), 'baqarah');
      expect(
        arabicMatch('\u0627\u0644\u0652\u0628\u064E\u0642\u064E\u0631\u064E\u0629'),
        '\u0627\u0644\u0628\u0642\u0631\u0647',
      );
      expect(arabicDigits(604), '\u0666\u0660\u0664');
    });
  });

  test('lane html: hidden spans dropped, italics and quotes kept', () {
    final span = laneSpan(
      'a <i>b</i> <span class="pb" data-page="5"></span><span hidden>x</span><q>c</q> &amp; d',
      const TextStyle(fontSize: 15),
    );
    expect(span.toPlainText(), 'a b “c” & d');
    final italic = (span.children!.whereType<TextSpan>().firstWhere((s) => s.text == 'b')).style!;
    expect(italic.fontStyle, FontStyle.italic);
  });
}
