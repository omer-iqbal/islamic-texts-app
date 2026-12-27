/// The reader's choice to hide the numbers and marks that Shamela's copy, or the print, puts in a hadith's
/// running text (issue 104; the user, 2026-12-26: "add a setting in the app to hide extraneous metadata from
/// the print. Turn it on by default."). Only what is shown changes: the stored words stay as they are, and
/// every word keeps its position (the isnad runs and the word links count from them).
///
/// Hidden, when the setting is on (code/docs/hadith-sources.md, "The setting that hides the copy's marks"):
/// - the further-chain marks of Muslim's copy, "N - m - (M)" where the print has "(...)": the lone mim word
///   with its numbers (also Bukhari's "(m)" and Nasa'i's two);
/// - hadith numbers inside the text: "(1333) -", "(2914/ 2913)", "202 -", Malik's "[428]";
/// - the copy's footnote marks "(\u00AC1)", whose notes the app does not show;
/// - Tirmidhi's "[[mukarrar 3722]]" (the copy's note that the hadith is repeated).
/// Quran verse references, "[al-Baqara: 219]", stay: they say which verse is quoted.
library;

import 'package:material_ui/material_ui.dart';
import 'package:sqflite/sqflite.dart';

import 'content.dart';
import 'settings.dart';

const _d = '[0-9\u0660-\u0669\u06F0-\u06F9]';
final _digit = RegExp(_d);
final _footnote = RegExp('\\s*\\(\u00AC$_d+\\)');
final _bracketed = RegExp('\\s*\\($_d+(?:\\s*[/\\-]\\s*$_d+)*\\)(?:\\s*-)?');
final _squareNumber = RegExp('\\s*\\[$_d+\\](?:\\s*-)?');
final _dashedNumber = RegExp('\\s*(?<!\\S)$_d+\\s*-(?=\\s|\$)');
final _trailingNumber = RegExp('\\s*$_d+\\s*\$');
const _mim = '\u0645';

/// Whether [w] is a mark, not a word of the hadith: the lone mim of a further chain with its numbers, or
/// the copy's "[[repeated N]]" note.
bool isPrintMark(HadithWord w) {
  final around = w.pre + w.post;
  if (w.text == _mim && (_digit.hasMatch(around) || around.contains('('))) return true;
  return w.pre.startsWith('[[') && w.post.endsWith(']]') && _digit.hasMatch(w.post);
}

/// [s] (a word's punctuation before or after it) without the numbers and footnote marks in it.
String withoutPrintNumbers(String s) =>
    s.replaceAll(_footnote, '').replaceAll(_bracketed, '').replaceAll(_squareNumber, '').replaceAll(_dashedNumber, '');

/// [words] as shown with the marks hidden: the same length and order, null for a hidden word, the others'
/// punctuation without the numbers in it (and without the number just before a hidden mark: "4931 (m)").
List<HadithWord?> withoutPrintMarks(List<HadithWord> words) => [
  for (final (i, w) in words.indexed)
    if (isPrintMark(w)) null else _cleaned(w, nextHidden: i + 1 < words.length && isPrintMark(words[i + 1])),
];

HadithWord _cleaned(HadithWord w, {required bool nextHidden}) {
  final pre = withoutPrintNumbers(w.pre);
  var post = withoutPrintNumbers(w.post);
  if (nextHidden) post = post.replaceAll(_trailingNumber, '');
  if (pre == w.pre && post == w.post) return w;
  return HadithWord(w.position, w.text, pre, post, w.part, w.analysis, w.printed);
}

const _vowel = '[\u064B-\u0652\u0670]*';

/// [letters] with any vowel marks after each letter, either alif, and any spaces between the words.
String _loose(String letters) => [
  for (final c in letters.split(''))
    c == ' '
        ? r'\s+'
        : c == '\u0627'
        ? '[\u0627\u0671]$_vowel'
        : '$c$_vowel',
].join();

// The Bismillah the print sets over a book's heading (Muslim's, al-Nasa'i's, Bukhari's first chapters): the
// ligature or the words, and the full stop, comma or colon after them.
final _bismillah = RegExp(
  '^\\s*(?:\uFDFD|${_loose('\u0628\u0633\u0645 \u0627\u0644\u0644\u0647 \u0627\u0644\u0631\u062D\u0645\u0646 '
  '\u0627\u0644\u0631\u062D\u064A\u0645')})\\s*[.\u060C:\u06D4]?\\s*',
);
// The book's number the print sets before its heading: "3 - ", "[35]", "(2)".
final _headingNumber = RegExp('^\\s*(?:\\[$_d+\\]|\\($_d+\\)|$_d+\\s*-)\\s*');
// A heading the editor bracketed whole: "(kitab al-hayd)", "[iftitah al-kitab ...]".
final _wrapped = RegExp(r'^\(([^()]*)\)$|^\[([^\[\]]*)\]$');

/// A book's or chapter's title as the lists of books and chapters show it (the user, 2026-12-27): without
/// the Bismillah the print sets over a book's heading, the book's number the print sets before it (the list
/// shows its own) and the brackets of a heading the editor bracketed whole. The hadith page and the stored
/// title keep them.
/// Where the print starts a new line inside a hadith (hadith_paragraph: al-Tirmidhi's gradings, issue 78):
/// the positions of the words that start one; none in a build without the table.
Future<Set<int>> hadithParagraphStarts(DatabaseExecutor h, String key) async {
  final has = await h.rawQuery("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'hadith_paragraph'");
  if (has.isEmpty) return {};
  final r = await h.rawQuery('SELECT position FROM hadith_paragraph WHERE hadith_key = ?', [key]);
  return {for (final x in r) x['position'] as int};
}

/// [words] (null: a hidden mark, keeping its place) cut into paragraphs where a word of [starts] begins one,
/// each word with its index in [words]. One paragraph when [starts] is empty.
List<List<(int, HadithWord)>> hadithParagraphs(List<HadithWord?> words, Set<int> starts) {
  final out = <List<(int, HadithWord)>>[[]];
  for (final (i, w) in words.indexed) {
    if (w == null) continue;
    if (starts.contains(w.position) && out.last.isNotEmpty) out.add([]);
    out.last.add((i, w));
  }
  return out;
}

/// What a hadith's key says that its header number does not: a key N-2 is the second hadith the print
/// numbers N (issue 78, the user's rule of 2026-12-27: al-Nasa'i 5564-2); empty for any other key.
String keyNote(String key) {
  final m = RegExp(r':(\d+)-(\d+)$').firstMatch(key);
  if (m == null) return '';
  return 'The print numbers this hadith ${m[1]}, as it does the one before it; here it is ${m[1]}-${m[2]}.';
}

String listTitle(String title) {
  var t = hidePrintMarks(title).trim();
  t = t.replaceFirst(_bismillah, '').replaceFirst(_headingNumber, '').trim();
  final m = _wrapped.firstMatch(t);
  return m == null ? t : (m[1] ?? m[2]!).trim();
}

/// The colour of a hadith's chain of narrators (isnad): the text's colour, faded so that the hadith's own text
/// (matn) stands out, and faded less on dark paper (the user, 2026-12-27: "the isnad on hadith page is very
/// dim esp on blue theme (and somewhat on dark theme)").
Color isnadColour(BuildContext context) {
  final pal = Palette.of(context);
  return pal.ink.withValues(alpha: pal.paper.computeLuminance() < 0.5 ? 0.78 : 0.65);
}

/// The switch on the Settings page.
class HadithMarksControl extends StatelessWidget {
  const HadithMarksControl({super.key});

  @override
  Widget build(BuildContext context) {
    final s = Settings.of(context);
    return SwitchListTile(
      key: const ValueKey('hide_print_marks'),
      contentPadding: EdgeInsets.zero,
      title: const Text('Hide numbers and marks in the text'),
      subtitle: const Text(
        "The copy's further-chain marks, hadith numbers inside the text and footnote marks. "
        'The stored text keeps them.',
      ),
      value: s.hidePrintMarks,
      onChanged: (v) => s.hidePrintMarks = v,
    );
  }
}
