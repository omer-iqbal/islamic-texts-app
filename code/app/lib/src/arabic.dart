/// Small text helpers. Arabic constants are written as escapes (project rule).
library;

const String surahWord = '\u0633\u0648\u0631\u0629'; // "surah"
const String juzWord = '\u0627\u0644\u062C\u0632\u0621'; // "al-juz'"
const String pageWord = '\u0635\u0641\u062D\u0629'; // "page"

/// 0-9 as Arabic-Indic digits (as printed in the mushaf).
String arabicDigits(int n) => n.toString().split('').map((d) => String.fromCharCode(0x0660 + int.parse(d))).join();

/// Arabic-Indic (U+0660..) and Persian (U+06F0..) digits to ASCII.
String asciiDigits(String s) => s.replaceAllMapped(RegExp('[\u0660-\u0669\u06F0-\u06F9]'), (m) {
  final c = m[0]!.codeUnitAt(0);
  return String.fromCharCode(0x30 + (c >= 0x06F0 ? c - 0x06F0 : c - 0x0660));
});

/// Matching form for search: no harakat or Quranic marks, one alif, no tatweel.
String arabicMatch(String s) => s
    .replaceAll(RegExp('[\u0610-\u061A\u064B-\u065F\u0670\u06D6-\u06ED\u0640]'), '')
    .replaceAll(RegExp('[\u0622\u0623\u0625\u0671]'), '\u0627')
    .replaceAll('\u0629', '\u0647')
    .replaceAll('\u0649', '\u064A');

/// Matching form for Latin names: lower case letters only, without "al".
String latinMatch(String s) {
  final t = s.toLowerCase().replaceAll(RegExp(r'[^a-z]'), '');
  return t.startsWith('al') && t.length > 3 ? t.substring(2) : t;
}
