/// Small text helpers. Arabic constants are written as escapes (project rule).
library;

const String surahWord = 'سورة'; // "surah"
const String juzWord = 'الجزء'; // "al-juz'"

/// 0-9 as Arabic-Indic digits (as printed in the mushaf).
String arabicDigits(int n) =>
    n.toString().split('').map((d) => String.fromCharCode(0x0660 + int.parse(d))).join();

/// Arabic-Indic (U+0660..) and Persian (U+06F0..) digits to ASCII.
String asciiDigits(String s) => s.replaceAllMapped(RegExp('[٠-٩۰-۹]'), (m) {
      final c = m[0]!.codeUnitAt(0);
      return String.fromCharCode(0x30 + (c >= 0x06F0 ? c - 0x06F0 : c - 0x0660));
    });

/// Matching form for search: no harakat or Quranic marks, one alif, no tatweel.
String arabicMatch(String s) => s
    .replaceAll(RegExp('[ؐ-ًؚ-ٰٟۖ-ۭـ]'), '')
    .replaceAll(RegExp('[آأإٱ]'), 'ا')
    .replaceAll('ة', 'ه')
    .replaceAll('ى', 'ي');

/// Matching form for Latin names: lower case letters only, without "al".
String latinMatch(String s) {
  final t = s.toLowerCase().replaceAll(RegExp(r'[^a-z]'), '');
  return t.startsWith('al') && t.length > 3 ? t.substring(2) : t;
}
