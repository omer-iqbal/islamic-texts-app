import 'dart:io';

import 'package:flutter_test/flutter_test.dart';
import 'package:mushaf_study/src/edits/pieces.dart';
import 'package:path/path.dart' as p;

/// Every passage of a surah file in data/text/ (format of code/pipeline/14_text.py), by address.
Map<String, String> passages(File f) {
  final out = <String, String>{};
  var at = '', key = '';
  for (final para in f.readAsStringSync().trimRight().split('\n\n')) {
    final note = RegExp(r'^\[\^([^\]\s]+)\]: ').firstMatch(para);
    if (para.startsWith('## ')) {
      at = para.substring(3);
      key = '';
    } else if (note != null) {
      key = '$at note ${note[1]}';
      out[key] = para.substring(note.end);
    } else if (para.startsWith('    ')) {
      out[key] = '${out[key]}\n${para.substring(4)}';
    } else {
      key = at;
      out[key] = out.containsKey(key) ? '${out[key]}\n$para' : para;
    }
  }
  return out;
}

void main() {
  test('short text is one piece', () {
    expect(pieces('One. Two.'), ['One. Two.']);
    expect(pieces(''), ['']);
  });

  test('cut at paragraph ends first, newline kept at the end of its piece', () {
    final t = '${'a' * 8}\n${'b' * 8}\n${'c' * 8}';
    expect(pieces(t, max: 20), ['${'a' * 8}\n${'b' * 8}\n', 'c' * 8]);
  });

  test('a long paragraph is cut at sentence ends, a long sentence at a space', () {
    expect(pieces('Aaaa. Bbbb? Cccc! Dddd.', max: 12), ['Aaaa. Bbbb? ', 'Cccc! Dddd.']);
    expect(pieces('aaaa bbbb cccc dddd', max: 10), ['aaaa bbbb ', 'cccc dddd']);
    expect(pieces('a' * 25, max: 10), ['a' * 10, 'a' * 10, 'a' * 5]);
    expect(pieces('Urdu۔ Next۔ More', max: 12), ['Urdu۔ Next۔ ', 'More']);
  });

  test('no cut inside a note marker', () {
    final out = pieces('abcdefgh[^12345]ij', max: 10);
    expect(out.join(), 'abcdefgh[^12345]ij');
    expect(out.any((x) => x.contains('[^') && !x.contains(']')), isFalse);
  });

  test('every passage of data/text/: the pieces joined are the text (counts only)', () {
    final root = Directory(p.join('..', '..', 'data', 'text', 'quran'));
    if (!root.existsSync()) {
      markTestSkipped('data/text/ is not written yet');
      return;
    }
    var n = 0, cut = 0, over = 0;
    final wrong = <String>[];
    for (final f in root.listSync(recursive: true).whereType<File>().where((f) => f.path.endsWith('.md'))) {
      passages(f).forEach((at, text) {
        n++;
        final ps = pieces(text);
        if (ps.length > 1) cut++;
        over += ps.where((x) => x.length > 2000).length;
        if (ps.join() != text) wrong.add('${p.basename(f.parent.path)} ${p.basename(f.path)} $at');
      });
    }
    expect(n, greaterThan(100000));
    expect(cut, greaterThan(0));
    expect(wrong.take(5).toList(), isEmpty); // addresses only, never text
    expect(over, 0);
  });
}
