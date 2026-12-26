import 'package:flutter_test/flutter_test.dart';
import 'package:material_ui/material_ui.dart';
import 'package:mushaf_study/src/arabic.dart';
import 'package:mushaf_study/src/content.dart';
import 'package:mushaf_study/src/lane_html.dart';
import 'package:mushaf_study/src/search.dart';
import 'package:mushaf_study/src/surah_list.dart';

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
    test('a surah is found by the common spellings of its name', () {
      for (final (typed, name) in [
        ('baqarah', 'Al-Baqara'),
        ('al-fatihah', 'Al-Faatiha'),
        ('yasin', 'Yaseen'),
        ('al imran', 'Aal-i-Imraan'),
        ("an'am", "Al-An'aam"),
        ('nisa', 'An-Nisaa'),
        ('muhammad', 'Muhammad'),
      ]) {
        final surahs = [Surah(1, 1, true, 1, '', name, ''), const Surah(2, 1, true, 1, '', 'Qaaf', '')];
        expect([for (final s in surahsFor(surahs, NameQuery(typed))) s.id], [1], reason: typed);
      }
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

  group('lane html layout', () {
    const base = TextStyle(fontSize: 15);
    // jaEala (vowelled) and jEl (unvowelled lookup spelling)
    const vowelled = '\u062C\u064E\u0639\u064E\u0644\u064E';
    const bare = '\u062C\u0639\u0644';
    String plain(String html) => laneSpan(html, base).toPlainText();

    test('source newlines are spaces; headword block runs on with aor.', () {
      final html =
          '<span class="tei-form">\n<span class="tei-itype">1</span>\n'
          '<span class="ar orth" lang="ar">$vowelled</span>\n'
          '<span class="ar orth" lang="ar">$bare</span>\n</span>, aor.\n  x, inf. n.';
      expect(plain(html), '1 $vowelled, aor. x, inf. n.');
    });

    test('a sense starts a new line with its label', () {
      final html = 'one. <span class="sense" data-type="b" data-n="2">-b2-</span> two';
      expect(plain(html), 'one.\nb2 two');
    });

    test('a word split at a page break is joined', () {
      expect(plain('com-\n<span class="pb" data-page="9"></span>\npassion'), 'compassion');
      expect(plain('end. <span class="pb"></span> Next'), 'end. Next');
    });

    test('the see-below arrow keeps its word on the same line', () {
      expect(plain('and \u2193\n<span class="ar arrow orth" lang="ar">$bare</span>'), 'and \u2193\u00A0$bare');
    });

    test('poetry rows are lines', () {
      final html = 'saying, <q><table><tr><td>$bare</td><td>$bare</td></tr><tr><td>$bare</td></tr></table></q> (K.)';
      expect(plain(html), 'saying, \u201C\n$bare\u2003\u2003$bare\n$bare\n\u201D (K.)');
    });
  });
}
