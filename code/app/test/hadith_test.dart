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
}
