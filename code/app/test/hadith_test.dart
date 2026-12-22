import 'package:flutter_test/flutter_test.dart';
import 'package:mushaf_study/src/content.dart';

void main() {
  test("the header's number: printed, else sunnah.com's Abd al-Baqi (labelled), else the in-book number", () {
    expect(hadithDisplayNumber('muslim', [('print_number', '3'), ('abd_al_baqi', '17')]), '17');
    expect(
      hadithDisplayNumber('muslim', [
        ('print_number', '3'),
        ('abd_al_baqi_fawaz', '8.01'),
        ('abd_al_baqi_fawaz', '8.02'),
      ]),
      '8 (sunnah.com)',
    );
    expect(hadithDisplayNumber('muslim', [('print_number', '3')]), 'in book 3');
    expect(hadithDisplayNumber('muslim', [('sunnah_com', '9')]), '');
    expect(hadithDisplayNumber('bukhari', [('print_number', '1'), ('sunnah_com', '1')]), '1');
    expect(hadithDisplayNumber('malik', [('abd_al_baqi_fawaz', '4')]), '');
  });

  test('hadith word: packed fields', () {
    final w = HadithWord.parse(3, '\u0642\u0627\u0644\t"\t:\ti\t42');
    expect((w.position, w.text, w.pre, w.post, w.part, w.analysis), (3, '\u0642\u0627\u0644', '"', ':', 'isnad', 42));
    expect(w.isIsnad, isTrue);
    final m = HadithWord.parse(1, '\u0642\u0627\u0644\t\t\t\t');
    expect((m.part, m.analysis), (null, null));
  });
  test('hadith numbers: Muslim by Abd al-Baqi, the others as printed', () {
    expect(hadithNumberScheme('muslim'), 'abd_al_baqi');
    for (final c in ['bukhari', 'abudawud', 'tirmidhi', 'nasai', 'ibnmajah', 'malik']) {
      expect(hadithNumberScheme(c), 'print_number');
    }
  });
  test('hadith word keys', () {
    expect(isHadithWord('bukhari:1#5'), isTrue);
    expect(isHadithWord('2:255:1'), isFalse);
  });
  test('feature labels: compound codes put together', () {
    const labels = {
      'feature:3MP': 'third person masculine plural',
      'feature:IV': 'Fourth form',
      'feature:SUBJ': 'Subjunctive mood',
      'feature:ACT PCPL': 'Active participle',
      'feature:MS': 'masculine singular',
    };
    expect(Content.featureLabels(['(IV)', 'MOOD:SUBJ', 'PRON:3MP', 'SP:kaAn'], labels), [
      'Fourth form',
      'Subjunctive mood',
      'pronoun: third person masculine plural',
      'k\u0101na and its sisters',
    ]);
    expect(Content.featureLabels(['ACT', 'PCPL', 'MS'], labels), ['Active participle', 'masculine singular']);
    expect(Content.featureLabels(['3', 'S', 'XYZ'], labels), ['third person', 'singular', 'XYZ']);
  });

  test('hadith source notes: every h02 source says where its analysis comes from', () {
    expect(Content.hadithSourceNote(null), startsWith('Not analysed'));
    expect(Content.hadithSourceNote('quran_form'), contains('same word form is in the Quran'));
    expect(Content.hadithSourceNote('quran_form_caseless'), contains('another case ending'));
    for (final s in ['farahidi 0.4.0', 'lane_headword 1.0', 'camel 1.6.0 + qalsadi 0.5.1']) {
      expect(Content.hadithSourceNote(s), allOf(startsWith('Machine analysed'), contains(s)));
    }
    expect(
      Content.hadithSourceNote('name 1.0'),
      allOf(startsWith('A name of a person, tribe or place'), contains('name 1.0'), contains('no Lane link')),
    );
  });
}
