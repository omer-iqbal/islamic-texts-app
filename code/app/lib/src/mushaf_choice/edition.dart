import 'dart:ui' show Locale;

/// The two printed mushafs the app can show (code/docs/indopak-mushaf.md).
/// Word keys ('s:a:w') are the same in both; only pages, lines and the
/// script on the page differ.
enum MushafEdition {
  /// KFGQPC Madinah mushaf, V1 1405H print: 604 pages, one font per page.
  madinah(604, 'Madinah (Uthmani)', '604 pages, the King Fahd Complex\'s Madinah print'),

  /// IndoPak mushaf (Qudratullah print, Indopak Nastaleeq font): 610 pages, one Unicode font.
  indopak(610, 'IndoPak', '610 pages, the South Asian script, as printed in Pakistan and India');

  const MushafEdition(this.pageCount, this.label, this.description);
  final int pageCount;
  final String label, description;

  static MushafEdition? fromName(String? name) => name == null ? null : values.asNameMap()[name];
}

/// Regions where the IndoPak mushaf is preselected on first launch (user
/// decision, 2026-12-13): South Asia and communities that mostly read it.
const indoPakRegions = {'PK', 'IN', 'BD', 'AF', 'NP', 'LK', 'MV', 'MU', 'ZA'};

/// Phone languages that preselect it in any region: Urdu, Sindhi, Kashmiri.
const indoPakLanguages = {'ur', 'sd', 'ks'};

/// The mushaf preselected for a phone set to [locales] (its language and
/// region list, primary first). Never uses location.
MushafEdition regionDefault(List<Locale> locales) {
  if (locales.isEmpty) return MushafEdition.madinah;
  if (indoPakRegions.contains(locales.first.countryCode?.toUpperCase())) return MushafEdition.indopak;
  if (locales.any((l) => indoPakLanguages.contains(l.languageCode.toLowerCase()))) return MushafEdition.indopak;
  return MushafEdition.madinah;
}

/// The IndoPak (Nastaleeq) letters are small for their font size: drawn this much larger than the Settings
/// size, with lines closer together than the Madinah text, in the ruku and verse views (the user asked for both, 2026-12-14).
const indoPakScale = 1.2, indoPakLineHeight = 1.6;
