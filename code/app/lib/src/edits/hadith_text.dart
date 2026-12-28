/// A hadith's Arabic as the reader corrects and verifies it against the print (the user, 2026-12-28; design:
/// code/docs/reviewed-edits.md). The app's text is Shamela's copy, or, once the reader has corrected or verified the
/// hadith and the computer has built it in, the reader's own saved text (hadith_reviewed.py). A waiting correction
/// is shown over the stored words: each word that stands for one of them keeps its isnad mark and its Word page.
library;

import 'dart:math' show max;
import 'dart:typed_data';

import 'package:sqflite/sqflite.dart';

import '../content.dart';
import '../hadith_shown.dart';

/// A hadith's Arabic as the app has it, in the form it is corrected in: a line break where the print starts a new line.
class HadithArabic {
  const HadithArabic({required this.editionId, required this.print, required this.text, this.page});

  /// The print's name in data/text/hadith ('tawq-al-najat-1422'), and in words.
  final String editionId, print;
  final String text;

  /// The volume and page of the print where it starts: '1:12'.
  final String? page;
}

Future<bool> _hasTable(DatabaseExecutor h, String name) async =>
    (await h.rawQuery("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?", [name])).isNotEmpty;

/// [words] as one text, as hadith_reviewed.py's `shown` writes it.
String hadithEditText(List<HadithWord> words, Set<int> starts) => [
  for (final (i, w) in words.indexed) ...[
    if (i > 0) starts.contains(w.position) ? '\n' : ' ',
    (w.pre + w.text + w.post).trim(),
  ],
].join();

/// The Arabic of the hadith [key]; null for one without words, or in a build that does not name its print.
Future<HadithArabic?> loadHadithArabic(DatabaseExecutor h, String key) async {
  if (!await _hasTable(h, 'hadith_collection')) return null;
  final r = await h.rawQuery(
    'SELECT c.edition, c.print_source, h.vol, h.page, t.words FROM hadith h '
    'JOIN hadith_collection c ON c.id = h.collection JOIN hadith_text t ON t.hadith_key = h.key WHERE h.key = ?',
    [key],
  );
  if (r.isEmpty || (r.first['words'] as String).isEmpty) return null;
  final x = r.first;
  // data/text/hadith/<collection>/<print>/shamela4
  final path = (x['print_source'] as String).split('/');
  final at = path.indexOf(key.split(':').first);
  if (at < 0 || at + 1 >= path.length) return null;
  final own = await _hasTable(h, 'hadith_reviewed')
      ? await h.rawQuery('SELECT text FROM hadith_reviewed WHERE hadith_key = ?', [key])
      : const <Map<String, Object?>>[];
  return HadithArabic(
    editionId: path[at + 1],
    print: x['edition'] as String,
    page: x['vol'] == null || x['page'] == null ? null : '${x['vol']}:${x['page']}',
    text: own.isNotEmpty
        ? own.first['text'] as String
        : hadithEditText([
            for (final (i, l) in (x['words'] as String).split('\n').indexed) HadithWord.parse(i + 1, l),
          ], await hadithParagraphStarts(h, key)),
  );
}

/// A corrected text as the hadith page shows it: [words], those that start a line ([starts]), and for each the index of
/// the stored word it stands for (null: a word the reader added or wrote anew).
typedef CorrectedHadith = ({List<HadithWord> words, Set<int> starts, List<int?> stored});

const _core = '\u0621-\u0652\u0670\u0671'; // letters, vowel marks and the tatweel (h01.split_token)
final _token = RegExp('^([^$_core]*)([$_core](?:.*[$_core])?)([^$_core]*)\$');
final _letter = RegExp('[\u0621-\u064A\u0671]');
final _spaceBeforeClosing = RegExp('\\s+(?=[\u060C.:,\u061B\u061F!])');
final _marks = RegExp('[\u064B-\u0652\u0670\u0640]');

String _letters(String word) => word.replaceAll(_marks, '');

/// The reader's corrected [text] over the [stored] words.
CorrectedHadith correctedHadith(String text, List<HadithWord> stored) {
  final found = <(String, String, String)>[];
  final starts = <int>{};
  var lead = '';
  for (final line in text.split('\n')) {
    final before = found.length;
    for (final t in line.split(RegExp(r'\s+')).where((t) => t.isNotEmpty)) {
      final m = _token.firstMatch(t);
      if (m == null || !_letter.hasMatch(m[2]!)) {
        if (found.isEmpty) {
          lead += '$t ';
        } else {
          final (pre, word, post) = found.last;
          found.last = (pre, word, '$post $t');
        }
        continue;
      }
      found.add((found.isEmpty ? lead + m[1]! : m[1]!, m[2]!, m[3]!));
    }
    if (before > 0 && found.length > before) starts.add(before + 1);
  }
  final at = _pairs([for (final w in stored) _letters(w.text)], [for (final (_, w, _) in found) _letters(w)]);
  final words = <HadithWord>[];
  String? part;
  for (final (i, (pre, word, post)) in found.indexed) {
    final from = at[i] == null ? null : stored[at[i]!];
    final same = from != null && _letters(from.text) == _letters(word);
    part = from == null ? part : from.part;
    words.add(
      HadithWord(i + 1, word, pre, post.replaceAll(_spaceBeforeClosing, ''), part, same ? from.analysis : null),
    );
    if (!same) at[i] = null;
  }
  return (words: words, starts: starts, stored: at);
}

/// For each of [now], the index of the word of [was] it stands for: the longest run of the same words in order, and
/// between them, where as many were replaced as written, one for one.
List<int?> _pairs(List<String> was, List<String> now) {
  final out = List<int?>.filled(now.length, null);
  var head = 0, end = 0;
  while (head < was.length && head < now.length && was[head] == now[head]) {
    out[head] = head++;
  }
  while (end < was.length - head && end < now.length - head && was[was.length - 1 - end] == now[now.length - 1 - end]) {
    end++;
    out[now.length - end] = was.length - end;
  }
  final n = was.length - head - end, m = now.length - head - end;
  // The length of the longest common run from (i, j) on.
  final best = [for (var i = 0; i <= n; i++) Int32List(m + 1)];
  for (var i = n - 1; i >= 0; i--) {
    for (var j = m - 1; j >= 0; j--) {
      best[i][j] = was[head + i] == now[head + j] ? best[i + 1][j + 1] + 1 : max(best[i + 1][j], best[i][j + 1]);
    }
  }
  var i = 0, j = 0, i0 = 0, j0 = 0;
  void replaced() {
    if (i - i0 != j - j0) return;
    for (var k = 0; k < i - i0; k++) {
      out[head + j0 + k] = head + i0 + k;
    }
  }

  while (i < n && j < m) {
    if (was[head + i] == now[head + j]) {
      replaced();
      out[head + j++] = head + i++;
      i0 = i;
      j0 = j;
    } else if (best[i + 1][j] >= best[i][j + 1]) {
      i++;
    } else {
      j++;
    }
  }
  i = n;
  j = m;
  replaced();
  return out;
}
