import 'package:flutter_test/flutter_test.dart';
import 'package:mushaf_study/src/content.dart';

void main() {
  test('hadith word: packed fields', () {
    final w = HadithWord.parse(3, '\u0642\u0627\u0644\t"\t:\ti\t42');
    expect((w.position, w.text, w.pre, w.post, w.part, w.analysis), (3, '\u0642\u0627\u0644', '"', ':', 'isnad', 42));
    expect(w.isIsnad, isTrue);
    final m = HadithWord.parse(1, '\u0642\u0627\u0644\t\t\t\t');
    expect((m.part, m.analysis), (null, null));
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
}
