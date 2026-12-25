import 'package:flutter_test/flutter_test.dart';
import 'package:mushaf_study/src/content.dart';

void main() {
  test("the header's number: only the print's (the user, 2026-12-23): printed, else Muslim's in-book number", () {
    expect(hadithDisplayNumber('muslim', [('print_number', '3'), ('abd_al_baqi', '17')]), '17');
    expect(
      hadithDisplayNumber('muslim', [
        ('print_number', '3'),
        ('abd_al_baqi_fawaz', '8.01'),
        ('abd_al_baqi_fawaz', '8.02'),
      ]),
      'in book 3',
    );
    expect(hadithDisplayNumber('muslim', [('print_number', '3')]), 'in book 3');
    expect(hadithDisplayNumber('muslim', [('sunnah_com', '9')]), '');
    expect(hadithDisplayNumber('muslim', [('abd_al_baqi_fawaz', '9')]), '');
    expect(hadithDisplayNumber('bukhari', [('print_number', '1'), ('sunnah_com', '1')]), '1');
    expect(hadithDisplayNumber('malik', [('abd_al_baqi_fawaz', '4')]), '');
    // one hadith printed with two numbers ("408 - 409 - ": Bukhari, issue 99)
    expect(
      hadithDisplayNumber('bukhari', [('print_number', '408'), ('sunnah_com', '408'), ('print_number', '409')]),
      '408, 409',
    );
  });

  test('hadith word: packed fields; the print form shown by default, the vowels on request', () {
    const qal = '\u0642\u0627\u0644', qalV = '\u0642\u064E\u0627\u0644\u064E';
    final w = HadithWord.parse(3, '$qalV\t"\t:\ti\t42\t$qal');
    expect((w.position, w.text, w.pre, w.post, w.part, w.analysis), (3, qalV, '"', ':', 'isnad', 42));
    expect(w.isIsnad, isTrue);
    expect((w.shown(vowels: false), w.shown(vowels: true)), (qal, qalV));
    final m = HadithWord.parse(1, '$qal\t\t\t\t\t');
    expect((m.part, m.analysis, m.shown(vowels: false)), (null, null, qal));
    expect(HadithWord.parse(1, '$qal\t\t\t\t').printed, qal); // a bundle without the print form
  });

  test("the English: a final full stop is the app's; less than half the same is marked", () {
    HadithEnglish e(String text, [double? same = 1]) => HadithEnglish('T', '1', text, same);
    expect(e('He said  ').shown, 'He said.');
    for (final t in ['He said.', 'Did he?', 'He said: "Go."', 'and so\u2026', '(He said.)']) {
      expect(e(t).shown, t);
    }
    expect(e('').shown, '');
    expect([e('x', 0.49).doubtful, e('x', 0.5).doubtful, e('x', null).doubtful], [true, false, true]);
    expect(const HadithEnglish('T', '1', 'x', null, placed: false).doubtful, isFalse);
  });

  test('the digitisation\'s Quran markers are hidden; the text is otherwise as stored', () {
    expect(hidePrintMarks('a @QB@b c@QE@ d'), 'a b c d');
    expect(hidePrintMarks('a  b'), 'a  b');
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
